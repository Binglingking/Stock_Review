import pytest
from app.utils.helpers import judge_hit, calc_tn_return, get_latest_price, get_price_on_nth_day
from app.models.price_track import PriceTrack


def test_judge_hit_up():
    assert judge_hit("up", 5.0) == "hit"
    assert judge_hit("up", -5.0) == "miss"
    assert judge_hit("up", None) == "pending"


def test_judge_hit_down():
    assert judge_hit("down", -5.0) == "hit"
    assert judge_hit("down", 5.0) == "miss"


def test_judge_hit_shock():
    assert judge_hit("shock", 1.0) == "hit"
    assert judge_hit("shock", -2.0) == "hit"
    assert judge_hit("shock", 5.0) == "miss"
    assert judge_hit("shock", -5.0) == "miss"


def test_judge_hit_zero_boundary():
    # up 方向 0 收益视为 miss（不涨即不中）
    assert judge_hit("up", 0) == "miss"
    assert judge_hit("down", 0) == "miss"
    # shock 方向 3% 边界：abs=3 不小于 3 → miss
    assert judge_hit("shock", 3.0) == "miss"
    assert judge_hit("shock", -2.99) == "hit"


def test_judge_hit_invalid_direction():
    assert judge_hit("invalid", 5.0) == "pending"


def _seed_prices(db, code="600519", start="2024-06-01", days=10, base=10.0):
    for i in range(days):
        date = f"2024-06-{i+1:02d}"
        db.add(PriceTrack(stock_code=code, trade_date=date, close_price=base + i))
    db.commit()


def test_calc_tn_return(db):
    _seed_prices(db)
    # 入选日 2024-06-01，T+1 = 第 1 个之后的交易日 06-02（价格 11）→ +10%
    assert calc_tn_return(db, "600519", "2024-06-01", 10.0, 1) == 10.0
    # T+3 = 06-04（价格 13）→ +30%
    assert calc_tn_return(db, "600519", "2024-06-01", 10.0, 3) == 30.0
    # 入选日当天价格不参与计算：T+1 用 06-02 而非 06-01
    assert calc_tn_return(db, "600519", "2024-06-01", 10.0, 1) == 10.0
    # 数据不足（T+11 需要 11 个交易日，只有 10 个）→ None
    assert calc_tn_return(db, "600519", "2024-06-01", 10.0, 11) is None
    # 非法参数
    assert calc_tn_return(db, "600519", "2024-06-01", 0, 1) is None
    assert calc_tn_return(db, "600519", "2024-06-01", 10.0, 0) is None


def test_get_latest_price(db):
    _seed_prices(db)
    assert get_latest_price(db, "600519") == 19.0
    assert get_latest_price(db, "000001") is None


def test_get_price_on_nth_day(db):
    _seed_prices(db)
    assert get_price_on_nth_day(db, "600519", "2024-06-01", 1) == 11.0
    # 2024-06-05 之后：06-06(15), 06-07(16) → 第2个 = 16
    assert get_price_on_nth_day(db, "600519", "2024-06-05", 2) == 16.0
    assert get_price_on_nth_day(db, "600519", "2024-06-05", 99) is None
