"""策略体系测试：预设模板落库、CRUD、状态流转、复制、双口径验证。"""

import json

import pytest
from app.services import strategy as strategy_service


@pytest.fixture
def seeded(db):
    """向测试库落库 12 条预设模板，返回 id 映射。"""
    added = strategy_service.seed_presets(db)
    strategies = strategy_service.list_strategies(db)
    by_key = {s["template_key"]: s for s in strategies}
    return {"added": added, "by_key": by_key}


def test_seed_presets_idempotent(seeded):
    assert seeded["added"] == 12
    assert set(seeded["by_key"].keys()) == {
        "T1", "T2", "T3", "T4", "T5", "T6", "T7", "S0", "S1", "S2", "S3", "S4",
    }


def test_presets_are_draft(seeded):
    assert all(s["status"] == "draft" for s in seeded["by_key"].values())
    assert all(s["source"] == "preset" for s in seeded["by_key"].values())


def test_template_content_complete(seeded):
    s1 = seeded["by_key"]["S1"]  # 涨停隔夜
    assert s1["system"] == "tactical"
    assert s1["schedule"] == "14:00"
    assert s1["conditions"]["filters"][0]["field"] == "board"
    t5 = seeded["by_key"]["T5"]  # 主线卖出纪律
    assert t5["risk"]["stop_loss_pct"] == -8
    assert t5["risk"]["take_profit"]["enable_pct"] == 15
    s0 = seeded["by_key"]["S0"]  # 短线铁律
    assert s0["risk"]["max_single_position_pct"] == 10


def test_activate_strategy(seeded, db):
    s = seeded["by_key"]["T1"]
    updated = strategy_service.set_status(db, s["id"], "active")
    assert updated.status == "active"
    assert updated.enabled_from


def test_preset_cannot_delete(seeded, db):
    s = seeded["by_key"]["T1"]
    with pytest.raises(ValueError):
        strategy_service.set_status(db, s["id"], "deleted")


def test_copy_template_creates_custom(seeded, db):
    s = seeded["by_key"]["S1"]
    data = {"name": "涨停隔夜 v2", "from_template_id": s["id"]}
    new = strategy_service.create_custom_strategy(db, data)
    assert new.source == "custom"
    assert new.version == 2
    assert new.schedule == "14:00"  # 继承模板 schedule
    assert json.loads(new.conditions) == s["conditions"]


def test_copy_same_template_version_chain(seeded, db):
    s = seeded["by_key"]["S1"]
    v1 = strategy_service.create_custom_strategy(db, {"from_template_id": s["id"]})
    v2 = strategy_service.create_custom_strategy(db, {"from_template_id": s["id"]})
    assert v1.version == 2
    assert v2.version == 3
    assert v1.superseded_by == v2.id


def test_create_custom_with_conditions(seeded, db):
    data = {
        "name": "自定义回踩策略",
        "system": "custom",
        "category": "buy",
        "conditions": {"filters": [{"field": "pattern", "op": "eq", "value": "回踩5日线"}], "logic": "and"},
        "risk": {"stop_loss_pct": -5},
        "schedule": "manual",
    }
    s = strategy_service.create_custom_strategy(db, data)
    assert s.source == "custom"
    assert s.status == "draft"
    assert s.schedule == "manual"


def test_archive_and_recover(seeded, db):
    s = seeded["by_key"]["T2"]
    strategy_service.set_status(db, s["id"], "archived")
    assert strategy_service.get_strategy(db, s["id"]).status == "archived"
    strategy_service.set_status(db, s["id"], "active")
    assert strategy_service.get_strategy(db, s["id"]).status == "active"


def test_validation_empty(seeded, db):
    v = strategy_service.get_validation(db, seeded["by_key"]["T1"]["id"])
    assert v["pool_tn"]["samples"] == 0
    assert v["holding_pnl"]["samples"] == 0


def test_validation_pool_tn(seeded, db):
    from app.models.stock_pool import StockPool
    db.add(StockPool(pool_type="funnel", stock_code="601138", stock_name="工业富联",
                     add_date="2026-08-01", add_price=70.0, predict_direction="up",
                     status="closed", strategy_id=seeded["by_key"]["T2"]["id"]))
    db.add(StockPool(pool_type="funnel", stock_code="600206", stock_name="有研新材",
                     add_date="2026-08-01", add_price=50.0, predict_direction="up",
                     status="closed", strategy_id=seeded["by_key"]["T2"]["id"]))
    db.commit()
    # 无 price_track 数据 → judged 为 0，但 samples 应为 2
    v = strategy_service.get_validation(db, seeded["by_key"]["T2"]["id"])
    assert v["pool_tn"]["samples"] == 2


def test_validation_holding_pnl(seeded, db):
    from app.models.holding import Holding
    sid = seeded["by_key"]["T5"]["id"]
    db.add(Holding(stock_code="601138", stock_name="工业富联", action="buy",
                   trade_date="2026-08-01", price=70.0, quantity=100, fee=2.0, strategy_id=sid))
    db.add(Holding(stock_code="601138", stock_name="工业富联", action="sell",
                   trade_date="2026-08-03", price=75.0, quantity=100, fee=2.0, strategy_id=sid))
    db.commit()
    v = strategy_service.get_validation(db, sid)
    hp = v["holding_pnl"]
    assert hp["samples"] == 1
    assert hp["win_rate"] == 100
    assert hp["total_pnl"] > 0
