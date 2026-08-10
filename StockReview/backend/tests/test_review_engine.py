"""复盘引擎测试：日报六区块、错误识别（追高/乱止损/计划外/破位未走）。"""

import pytest
from app.services import review_engine, risk_engine
from app.models.holding import Holding
from app.models.stock_pool import StockPool
from app.models.price_track import PriceTrack


def _add_holding(db, code, name, action, date, price, qty, fee=0, note=None):
    db.add(Holding(stock_code=code, stock_name=name, action=action,
                   trade_date=date, price=price, quantity=qty, fee=fee, note=note))


def test_empty_day_report(db):
    report = review_engine.build_daily_report(db, "2026-08-06")
    assert report["report_date"] == "2026-08-06"
    assert report["weekday"] == "周四"
    s = report["sections"]
    assert s["trades"] == []
    assert s["risks"] == []
    assert s["errors"] == []
    assert set(s.keys()) == {"trades", "pnl", "risks", "tn_hits", "errors", "suggestions"}


def test_report_with_trades_and_errors(db):
    # 计划书：工业富联 计划进场价 70
    db.add(StockPool(pool_type="funnel", stock_code="601138", stock_name="工业富联",
                     add_date="2026-08-01", add_price=70.0, predict_direction="up",
                     target_price=80.0, stop_price=65.0))
    db.commit()
    # 当日：追高买入（72 > 70×1.02）+ 计划外买入（无计划书的票）
    _add_holding(db, "601138", "工业富联", "buy", "2026-08-06", 72.0, 100)
    _add_holding(db, "000063", "中兴通讯", "buy", "2026-08-06", 35.0, 300)
    db.commit()

    report = review_engine.build_daily_report(db, "2026-08-06")
    errors = report["sections"]["errors"]
    types = {e["type"] for e in errors}
    assert "追高" in types
    assert "计划外操作" in types
    assert report["sections"]["trades"][0]["has_plan"] is True


def test_analyze_holdings_risk_break_stop(db):
    db.add(StockPool(pool_type="funnel", stock_code="600206", stock_name="有研新材",
                     add_date="2026-08-01", add_price=50.0, predict_direction="up", stop_price=56.66))
    db.add(PriceTrack(stock_code="600206", trade_date="2026-08-05", close_price=55.0))
    _add_holding(db, "600206", "有研新材", "buy", "2026-08-01", 50.0, 100)
    db.commit()
    risks = risk_engine.analyze_holdings_risk(db)
    assert len(risks) == 1
    assert risks[0]["type"] == "破位未走"
    assert risks[0]["stock_code"] == "600206"


def test_no_risk_when_price_above_stop(db):
    db.add(StockPool(pool_type="funnel", stock_code="601138", stock_name="工业富联",
                     add_date="2026-08-01", add_price=70.0, predict_direction="up", stop_price=65.0))
    db.add(PriceTrack(stock_code="601138", trade_date="2026-08-05", close_price=68.0))
    _add_holding(db, "601138", "工业富联", "buy", "2026-08-01", 70.0, 100)
    db.commit()
    assert risk_engine.analyze_holdings_risk(db) == []


def test_report_generate_and_get(db):
    result = review_engine.generate_and_save(db, "2026-08-06")
    assert result["report"]["report_date"] == "2026-08-06"
    assert "# 复盘日报" in result["md"]
    # 幂等覆盖
    result2 = review_engine.generate_and_save(db, "2026-08-06")
    assert result2["report"]["report_date"] == "2026-08-06"
    got = review_engine.get_report(db, "2026-08-06")
    assert got["report"]["report_date"] == "2026-08-06"
    assert got["md"] == result["md"]


def test_suggestions_near_stop(db):
    db.add(StockPool(pool_type="funnel", stock_code="601138", stock_name="工业富联",
                     add_date="2026-08-01", add_price=70.0, predict_direction="up", stop_price=65.0))
    db.add(PriceTrack(stock_code="601138", trade_date="2026-08-05", close_price=66.2))  # 距止损 1.8%
    _add_holding(db, "601138", "工业富联", "buy", "2026-08-01", 70.0, 100)
    db.commit()
    sugs = review_engine._tomorrow_suggestions(db, "2026-08-06")
    assert any("接近止损" in s["action"] for s in sugs)
