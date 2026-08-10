from sqlalchemy.orm import Session
from sqlalchemy import asc
from app.models.price_track import PriceTrack

VALID_DIRECTIONS = {"up", "down", "shock"}
TN_PERIODS = [(1, "t1"), (3, "t3"), (7, "t7"), (30, "t30")]


def calc_tn_return(db: Session, stock_code: str, add_date: str, add_price: float, n: int) -> float | None:
    """T+N 收益率 = (第N个交易日收盘价 - 入选价) / 入选价 × 100%。

    - 只取入选日期之后（不含当日）的交易日
    - 数据不足 N 个交易日时返回 None（前端显示待定）
    """
    if add_price <= 0 or n <= 0:
        return None
    prices = (
        db.query(PriceTrack)
        .filter(PriceTrack.stock_code == stock_code, PriceTrack.trade_date > add_date)
        .order_by(asc(PriceTrack.trade_date))
        .all()
    )
    if len(prices) < n:
        return None
    target_price = prices[n - 1].close_price
    return round((target_price - add_price) / add_price * 100, 2)


def judge_hit(direction: str, return_rate: float | None) -> str:
    """根据预测方向与实际收益率判断命中。

    - up:   收益率 > 0 为 hit
    - down: 收益率 < 0 为 hit
    - shock: |收益率| < 3% 为 hit
    - 无数据或非法方向: pending
    """
    if return_rate is None:
        return "pending"
    if direction == "up":
        return "hit" if return_rate > 0 else "miss"
    if direction == "down":
        return "hit" if return_rate < 0 else "miss"
    if direction == "shock":
        return "hit" if abs(return_rate) < 3 else "miss"
    return "pending"


def get_latest_price(db: Session, stock_code: str) -> float | None:
    price = (
        db.query(PriceTrack)
        .filter(PriceTrack.stock_code == stock_code)
        .order_by(PriceTrack.trade_date.desc())
        .first()
    )
    return price.close_price if price else None


def get_price_on_nth_day(db: Session, stock_code: str, after_date: str, n: int) -> float | None:
    """获取 after_date 之后（不含当日）第 n 个交易日的收盘价。"""
    if n <= 0:
        return None
    prices = (
        db.query(PriceTrack)
        .filter(PriceTrack.stock_code == stock_code, PriceTrack.trade_date > after_date)
        .order_by(asc(PriceTrack.trade_date))
        .all()
    )
    if len(prices) < n:
        return None
    return prices[n - 1].close_price


def get_prev_close(db: Session, stock_code: str, trade_date: str) -> float | None:
    """获取 trade_date 之前的最近一个收盘价（用于计算今日盈亏）。"""
    price = (
        db.query(PriceTrack)
        .filter(PriceTrack.stock_code == stock_code, PriceTrack.trade_date < trade_date)
        .order_by(PriceTrack.trade_date.desc())
        .first()
    )
    return price.close_price if price else None
