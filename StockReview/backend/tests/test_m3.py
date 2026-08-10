"""M3 测试：批量粘贴解析、AI 助手意图识别与执行、验证看板汇总。"""

import pytest
from app.services import batch_import, ai_assistant
from app.models.stock_pool import StockPool


# ==================== 批量粘贴导入 ====================
def test_parse_simple_lines():
    text = "601138 工业富联 69.61\n600206 有研新材 51.76"
    r = batch_import.parse_batch_text(text)
    assert len(r["records"]) == 2
    assert r["records"][0]["stock_code"] == "601138"
    assert r["records"][0]["predict_direction"] == "up"  # 默认看涨
    assert r["records"][0]["add_date"]  # 默认今天


def test_parse_full_fields():
    text = "601138 工业富联 69.61 up 80 65 4 AI算力,CPO"
    r = batch_import.parse_batch_text(text)
    rec = r["records"][0]
    assert rec["target_price"] == 80
    assert rec["stop_price"] == 65
    assert rec["confidence"] == 4
    assert rec["tags"] == "AI算力,CPO"


def test_parse_with_type_and_date():
    text = "watch 2026-08-08 601138 工业富联 69.61"
    r = batch_import.parse_batch_text(text)
    rec = r["records"][0]
    assert rec["pool_type"] == "watch"
    assert rec["add_date"] == "2026-08-08"


def test_parse_errors_collected():
    text = "601138 工业富联\nxxx 名称 10.00\n600206 有研新材 51.76"
    r = batch_import.parse_batch_text(text)
    assert len(r["records"]) == 1  # 仅 600206 有效
    assert len(r["errors"]) == 2   # 601138 字段不足 + xxx 代码非法


def test_preview_rejects_non_mainboard():
    records = [{"stock_code": "300001", "stock_name": "特锐德", "add_price": 10.0,
                "pool_type": "funnel", "add_date": "2026-08-08", "predict_direction": "up"}]
    p = batch_import.preview_pool_records(records)
    assert len(p["rejected"]) == 1
    assert p["valid"] == []


def test_commit_pool_records(db):
    records = [{"stock_code": "601138", "stock_name": "工业富联", "add_price": 69.61,
                "pool_type": "funnel", "add_date": "2026-08-08", "predict_direction": "up",
                "target_price": 80.0, "stop_price": 65.0, "confidence": 4, "tags": "AI算力"}]
    r = batch_import.commit_pool_records(db, records)
    assert r["imported"] == 1
    pool = db.query(StockPool).filter(StockPool.stock_code == "601138").first()
    assert pool is not None
    assert pool.target_price == 80.0


# ==================== AI 助手（关键词模式） ====================
def test_ai_create_strategy_intent():
    r = ai_assistant._keyword_parse("新建策略：尾盘买回踩5日线，止损-8%，止盈20%", None)
    assert r["intent"] == "create_strategy"
    assert r["requires_confirm"] is True
    assert r["params"]["name"] == "尾盘买回踩5日线"
    assert r["params"]["risk"]["stop_loss_pct"] == -8
    assert r["params"]["risk"]["take_profit"]["enable_pct"] == 20


def test_ai_batch_import_intent():
    r = ai_assistant._keyword_parse("批量导入：\n601138 工业富联 69.61", None)
    assert r["intent"] == "batch_import_pool"
    assert r["preview"]["total"] == 1


def test_ai_report_intent():
    r = ai_assistant._keyword_parse("查一下今天的日报", None)
    assert r["intent"] == "get_report"
    assert r["requires_confirm"] is False


def test_ai_status_intent():
    r = ai_assistant._keyword_parse("停用策略「涨停隔夜」", None)
    assert r["intent"] == "change_status"
    assert r["params"]["status"] == "paused"
    assert r["params"]["name"] == "涨停隔夜"


def test_ai_unknown_intent():
    r = ai_assistant._keyword_parse("今天天气怎么样", None)
    assert r["intent"] == "unknown"


def test_ai_execute_create_strategy(db):
    result = ai_assistant.execute("create_strategy", {"name": "测试策略", "risk": {"stop_loss_pct": -8}}, db)
    assert result["ok"] is True
    assert result["data"]["source"] == "custom"


def test_ai_execute_batch_import(db):
    text = "601138 工业富联 69.61 up 80 65 4 AI算力\n300001 特锐德 10.00"
    result = ai_assistant.execute("batch_import_pool", {"text": text}, db)
    assert result["ok"] is True
    assert "1 条" in result["message"]  # 601138 入库，300001 被拒


def test_ai_execute_change_status(seeded_strategy, db):
    s = seeded_strategy
    result = ai_assistant.execute("change_status", {"name": s["name"], "status": "active"}, db)
    assert result["ok"] is True
    assert "active" in result["message"]


@pytest.fixture
def seeded_strategy(db):
    from app.services import strategy as svc
    svc.seed_presets(db)
    t1 = [s for s in svc.list_strategies(db) if s["template_key"] == "T1"][0]
    return t1


# ==================== 验证看板 ====================
def test_validation_summary_empty(db):
    from app.services import strategy as svc
    svc.seed_presets(db)
    summary = svc.get_validation_summary(db)
    assert len(summary) == 12
    assert all("pool_tn" in s and "holding_pnl" in s for s in summary)


def test_validation_summary_with_data(db):
    from app.services import strategy as svc
    from app.models.holding import Holding
    svc.seed_presets(db)
    t5 = [s for s in svc.list_strategies(db) if s["template_key"] == "T5"][0]
    db.add(Holding(stock_code="601138", stock_name="工业富联", action="buy",
                   trade_date="2026-08-01", price=70.0, quantity=100, fee=2.0, strategy_id=t5["id"]))
    db.add(Holding(stock_code="601138", stock_name="工业富联", action="sell",
                   trade_date="2026-08-03", price=75.0, quantity=100, fee=2.0, strategy_id=t5["id"]))
    db.commit()
    summary = svc.get_validation_summary(db)
    t5_row = next(s for s in summary if s["template_key"] == "T5")
    assert t5_row["holding_pnl"]["samples"] == 1
    assert t5_row["holding_pnl"]["win_rate"] == 100
