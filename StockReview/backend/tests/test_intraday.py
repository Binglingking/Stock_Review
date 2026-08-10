"""盘中监控测试：行情解析、强度评分、风控预警、节点记录。"""

import pytest
from app.services import intraday_service
from app.models.holding import Holding
from app.models.stock_pool import StockPool
from app.models.price_track import PriceTrack


def _fake_quote(code, price, prev, high=None, low=None, turnover=2.0, open_px=None, change_pct=None):
    return {
        "name": "测试股", "price": price, "prev_close": prev, "open": open_px or prev,
        "change": price - prev, "change_pct": change_pct if change_pct is not None else (price - prev) / prev * 100,
        "high": high or price, "low": low or price, "amount": 50000.0, "turnover": turnover,
        "amplitude": 3.0, "total_mv": 80.0, "time": "20260808100000",
    }


def _tencent_line(symbol, name, code, price, prev, high, low, turnover, change_pct, amount):
    """构造 50 字段腾讯行情行（关键索引与真实接口一致）。"""
    f = ["0"] * 50
    f[1] = name
    f[2] = code
    f[3] = str(price)
    f[4] = str(prev)
    f[5] = str(prev)
    f[30] = "20260807161435"
    f[31] = str(round(price - prev, 2))
    f[32] = str(change_pct)
    f[33] = str(high)
    f[34] = str(low)
    f[37] = str(amount)
    f[38] = str(turnover)
    f[43] = "3.0"
    f[45] = "80.0"
    return f'v_{symbol}="{ "~".join(f) }"'


def test_fetch_quotes_parses_tencent(monkeypatch):
    raw = ";".join([
        _tencent_line("sh601138", "工业富联", "601138", 68.18, 68.27, 69.65, 67.48, 0.81, -0.13, 1101424),
        _tencent_line("sh000300", "沪深300", "000300", 4694.44, 4651.31, 4706.73, 4649.58, 0.71, 0.93, 78840576),
    ])

    class FakeResp:
        def read(self):
            return raw.encode("gbk")

    def fake_urlopen(req, timeout=10):
        return FakeResp()

    monkeypatch.setattr("app.services.intraday_service.urllib.request.urlopen", fake_urlopen)
    quotes = intraday_service.fetch_quotes(["601138"])
    assert quotes["601138"]["price"] == 68.18
    assert quotes["601138"]["change_pct"] == -0.13
    assert quotes["601138"]["high"] == 69.65
    assert quotes["601138"]["turnover"] == 0.81
    assert quotes["000300"]["price"] == 4694.44
    assert intraday_service.get_benchmark_change(quotes) == 0.93


def test_strength_score_strong(monkeypatch, db):
    db.add(PriceTrack(stock_code="601138", trade_date="2026-08-04", close_price=65.0))
    db.add(PriceTrack(stock_code="601138", trade_date="2026-08-05", close_price=66.0))
    db.add(PriceTrack(stock_code="601138", trade_date="2026-08-06", close_price=67.0))
    db.add(PriceTrack(stock_code="601138", trade_date="2026-08-07", close_price=68.0))
    db.commit()
    q = _fake_quote("601138", 70.0, 68.0, change_pct=3.0, turnover=4.0)
    s = intraday_service.strength_score("601138", q, 0.5, db, main_flow_pct=2.0)
    assert 0 <= s["score"] <= 100
    assert s["level"] in ("强", "中", "弱")
    assert set(s["factors"].keys()) == {"relative_market", "volume", "ma", "fund", "chip"}


def test_alerts_break_stop(db):
    db.add(StockPool(pool_type="funnel", stock_code="600206", stock_name="有研新材",
                     add_date="2026-08-01", add_price=50.0, predict_direction="up", stop_price=56.66))
    db.add(Holding(stock_code="600206", stock_name="有研新材", action="buy",
                   trade_date="2026-08-01", price=50.0, quantity=100, fee=1.0))
    db.commit()
    quotes = {"600206": _fake_quote("600206", 55.0, 56.0)}
    positions = intraday_service.get_positions(db)
    alerts = intraday_service.compute_alerts(db, quotes, positions)
    assert any(a["type"] == "破位止损" for a in alerts)


def test_alerts_take_profit(db):
    db.add(StockPool(pool_type="funnel", stock_code="601138", stock_name="工业富联",
                     add_date="2026-08-01", add_price=70.0, predict_direction="up", stop_price=65.0))
    db.add(Holding(stock_code="601138", stock_name="工业富联", action="buy",
                   trade_date="2026-08-01", price=70.0, quantity=100, fee=1.0))
    db.add(PriceTrack(stock_code="601138", trade_date="2026-08-07", close_price=80.0))
    db.commit()
    # 浮盈 (82-70)/70 = 17.1% > 15%；止盈线 = max(77, 84*0.93=78.12, MA5) = 82；现价 82 ≤ 82 → 触发
    quotes = {"601138": _fake_quote("601138", 82.0, 80.0, high=84.0, low=81.0)}
    positions = intraday_service.get_positions(db)
    alerts = intraday_service.compute_alerts(db, quotes, positions)
    assert any(a["type"] == "移动止盈触发" for a in alerts)


def test_alerts_position_over_limit(db):
    db.add(Holding(stock_code="601138", stock_name="工业富联", action="buy",
                   trade_date="2026-08-01", price=70.0, quantity=1000, fee=1.0))
    db.add(Holding(stock_code="600206", stock_name="有研新材", action="buy",
                   trade_date="2026-08-01", price=50.0, quantity=100, fee=1.0))
    db.commit()
    quotes = {"601138": _fake_quote("601138", 70.0, 70.0),
              "600206": _fake_quote("600206", 50.0, 50.0)}
    positions = intraday_service.get_positions(db)
    alerts = intraday_service.compute_alerts(db, quotes, positions)
    assert any(a["type"] == "仓位超限" for a in alerts)


def test_capture_and_list_node(monkeypatch, db):
    db.add(Holding(stock_code="601138", stock_name="工业富联", action="buy",
                   trade_date="2026-08-01", price=70.0, quantity=100, fee=1.0))
    db.commit()

    def fake_fetch(codes, include_benchmark=True):
        return {"601138": _fake_quote("601138", 71.0, 70.0, change_pct=1.5),
                "000300": _fake_quote("000300", 4700.0, 4650.0, change_pct=1.1)}

    monkeypatch.setattr("app.services.intraday_service.fetch_quotes", fake_fetch)
    monkeypatch.setattr("app.services.intraday_service._fund_flow_map", lambda: {})
    result = intraday_service.capture_node(db, "10:30")
    assert result["ok"] is True
    nodes = intraday_service.list_nodes(db)
    assert len(nodes) == 1
    assert nodes[0]["node_label"] == "10:30"
    # 同日同节点覆盖
    intraday_service.capture_node(db, "10:30")
    assert len(intraday_service.list_nodes(db)) == 1


def test_node_times_defined():
    assert intraday_service.NODE_TIMES == ["09:45", "10:30", "13:30", "14:30", "14:55"]
