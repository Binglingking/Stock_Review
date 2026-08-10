"""M4 测试：筛选引擎（mock 行情）、五因子评分、日报评语。"""

import json
import pytest
from app.services import screener, review_engine, intraday_service
from app.models.strategy import Strategy
from app.models.screening_result import ScreeningResult


def _mk_snapshot():
    return [
        # (code, name, price, change_pct, turnover, amount, mcap, main_flow_pct)
        {"code": "601001", "name": "涨停主板股", "price": 10.0, "change_pct": 10.0,
         "turnover": 8.0, "amount": 8e8, "mcap": 60e8, "main_flow": 2e7, "main_flow_pct": 3.0},
        {"code": "600001", "name": "倍量活跃", "price": 20.0, "change_pct": 6.0,
         "turnover": 5.0, "amount": 1e9, "mcap": 80e8, "main_flow": 1e7, "main_flow_pct": 2.0},
        {"code": "000001", "name": "换手不足", "price": 15.0, "change_pct": 9.8,
         "turnover": 0.5, "amount": 1e9, "mcap": 50e8, "main_flow": 1e7, "main_flow_pct": 1.0},
        {"code": "600002", "name": "市值超标", "price": 30.0, "change_pct": 10.0,
         "turnover": 6.0, "amount": 2e9, "mcap": 500e8, "main_flow": 3e7, "main_flow_pct": 2.5},
        {"code": "300001", "name": "创业板", "price": 12.0, "change_pct": 10.0,
         "turnover": 6.0, "amount": 1e9, "mcap": 50e8, "main_flow": 1e7, "main_flow_pct": 1.5},
    ]


@pytest.fixture
def active_s1(db):
    """启用 S1 涨停隔夜（模板）。"""
    from app.services import strategy as svc
    svc.seed_presets(db)
    s1 = next(s for s in svc.list_strategies(db) if s["template_key"] == "S1")
    svc.set_status(db, s1["id"], "active")
    return s1


def test_match_item_rule(active_s1, db):
    s = db.query(Strategy).filter(Strategy.id == active_s1["id"]).first()
    filters = screener._extract_filters(s)
    assert filters  # S1 有 6 个条件
    hit = screener._match_item(_mk_snapshot()[0], filters)
    assert "涨停" in hit
    assert "市值≤100亿" in hit


def test_match_item_rejects_turnover(active_s1, db):
    s = db.query(Strategy).filter(Strategy.id == active_s1["id"]).first()
    filters = screener._extract_filters(s)
    hit = screener._match_item(_mk_snapshot()[2], filters)  # 换手 0.5%
    assert hit == []


def test_run_screening_mock(monkeypatch, active_s1, db):
    monkeypatch.setattr("app.services.market_data.fetch_market_snapshot", lambda force=False: _mk_snapshot())
    s = db.query(Strategy).filter(Strategy.id == active_s1["id"]).first()
    result = screener.run_screening(db, s)
    assert result["total_scanned"] == 5
    assert result["candidates"] >= 1
    # 只应有 601001（涨停+市值≤100亿+换手≥1%）和 600001（倍量）
    codes = {c["stock_code"] for c in result["top"]}
    assert "601001" in codes
    assert "600001" in codes
    assert "300001" not in codes  # 创业板被快照层过滤


def test_screening_result_saved_and_listed(monkeypatch, active_s1, db):
    monkeypatch.setattr("app.services.market_data.fetch_market_snapshot", lambda force=False: _mk_snapshot())
    s = db.query(Strategy).filter(Strategy.id == active_s1["id"]).first()
    screener.run_screening(db, s)
    rows = db.query(ScreeningResult).all()
    assert len(rows) >= 1
    listed = screener.list_results(db)
    listed_codes = {r["stock_code"] for r in listed}
    assert "601001" in listed_codes
    assert "600001" in listed_codes
    assert "300001" not in listed_codes


def test_screening_requires_active(active_s1, db):
    from app.services import strategy as svc
    svc.set_status(db, active_s1["id"], "paused")
    with pytest.raises(screener.ScreenerError):
        screener.run_strategy_by_id(db, active_s1["id"])


def test_screening_invalid_strategy(db):
    with pytest.raises(screener.ScreenerError):
        screener.run_strategy_by_id(db, 99999)


# ==================== 五因子强度 ====================
def test_strength_five_factors(db):
    db.add(__import__("app.models.price_track", fromlist=["PriceTrack"]).PriceTrack(
        stock_code="601138", trade_date="2026-08-06", close_price=67.0))
    db.add(__import__("app.models.price_track", fromlist=["PriceTrack"]).PriceTrack(
        stock_code="601138", trade_date="2026-08-07", close_price=68.0))
    db.commit()
    q = {"price": 70.0, "change_pct": 2.0, "turnover": 4.0, "prev_close": 68.0}
    s = intraday_service.strength_score("601138", q, 0.5, db, main_flow_pct=3.0)
    assert set(s["factors"].keys()) == {"relative_market", "volume", "ma", "fund", "chip"}
    assert s["factors"]["fund"] > 10  # 主力净流入为正 → 资金分高
    assert 0 <= s["score"] <= 100


def test_strength_fund_missing_neutral(db):
    q = {"price": 70.0, "change_pct": 1.0, "turnover": 2.0, "prev_close": 69.0}
    s = intraday_service.strength_score("601138", q, 0.0, db, main_flow_pct=None)
    assert s["factors"]["fund"] == 10.0
    assert any("资金" in n for n in s["notes"])


# ==================== 日报评语 ====================
def test_rule_comment_no_trade():
    report = {
        "report_date": "2026-08-08",
        "weekday": "周六",
        "sections": {
            "trades": [], "errors": [], "risks": [],
            "pnl": {"total_assets": 100000, "today_pnl": 0, "realized_pnl": 0},
            "suggestions": [], "tn_hits": [],
        },
    }
    c = review_engine._rule_comment(report)
    assert "今日无交易" in c


def test_rule_comment_with_errors():
    report = {
        "report_date": "2026-08-08",
        "weekday": "周六",
        "sections": {
            "trades": [{"action": "buy"}],
            "errors": [{"type": "追高"}, {"type": "计划外操作"}],
            "risks": [],
            "pnl": {"total_assets": 100000, "today_pnl": -500, "realized_pnl": 0},
            "suggestions": [], "tn_hits": [],
        },
    }
    c = review_engine._rule_comment(report)
    assert "追高" in c
    assert "计划外操作" in c


def test_ai_comment_falls_back(db, monkeypatch):
    monkeypatch.setattr("app.services.ai_assistant.llm_enabled", lambda: True)
    monkeypatch.setattr("app.services.ai_assistant.llm_chat", lambda *a, **k: None)
    report = review_engine.build_daily_report(db, "2026-08-08")
    c = review_engine._ai_comment(report)
    assert c is None  # LLM 失败返回 None → 规则兜底
    comment = review_engine._rule_comment(report)
    assert isinstance(comment, str) and comment.endswith("。")


def test_generate_with_comment(db):
    result = review_engine.generate_and_save(db, "2026-08-08")
    assert result["report"].get("comment")
    assert "复盘评语" in result["md"]
