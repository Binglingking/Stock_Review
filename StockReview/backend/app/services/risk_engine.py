"""错误识别规则引擎：把复盘经验固化成可计算的规则，自动打标。

错误标签（首批 5 类 + 持仓风险）：
- 追高          : 买入价 > 计划进场价 × 1.02（对照 stock_pool 中该股最近计划）
- 乱止损/未按计划: 卖出价高于计划止损价且未触发止盈规则（卖早了/乱卖）
- 破位未走      : 最新收盘价 < 计划止损价 仍持仓
- 逆势          : 买入当日大盘（沪深300）下跌 > 0.5%（无大盘数据时跳过）
- 计划外操作    : 有交易但该股从未入池（无计划书）
"""

from sqlalchemy.orm import Session
from app.models.holding import Holding
from app.models.stock_pool import StockPool
from app.utils.helpers import get_latest_price

RULE_NAMES = ("追高", "乱止损/未按计划", "破位未走", "逆势", "计划外操作")


def _latest_pool_plan(db: Session, stock_code: str) -> StockPool | None:
    """该股最近一条股票池计划（用于对照）。"""
    return (
        db.query(StockPool)
        .filter(StockPool.stock_code == stock_code)
        .order_by(StockPool.add_date.desc())
        .first()
    )


def _benchmark_change(db: Session, trade_date: str) -> float | None:
    """买入当日沪深300涨跌幅（%）。无基准数据返回 None（跳过逆势判断）。"""
    from app.models.price_track import PriceTrack
    bench = "000300"
    rows = (
        db.query(PriceTrack)
        .filter(PriceTrack.stock_code == bench, PriceTrack.trade_date <= trade_date)
        .order_by(PriceTrack.trade_date.desc())
        .limit(2)
        .all()
    )
    if len(rows) < 2:
        return None
    prev, cur = rows[1], rows[0]
    if cur.trade_date != trade_date:
        return None
    return round((cur.close_price - prev.close_price) / prev.close_price * 100, 2)


def analyze_errors(db: Session, trade_date: str) -> list[dict]:
    """识别 trade_date 当日的错误操作。返回错误列表。"""
    errors = []
    trades = (
        db.query(Holding)
        .filter(Holding.trade_date == trade_date)
        .order_by(Holding.id.asc())
        .all()
    )
    if not trades:
        return errors

    for t in trades:
        plan = _latest_pool_plan(db, t.stock_code)
        # 计划外操作：该股从未入池
        if plan is None:
            errors.append({
                "type": "计划外操作",
                "stock_code": t.stock_code,
                "stock_name": t.stock_name,
                "date": trade_date,
                "detail": f"{t.action} {t.stock_code} {t.quantity}股，但该股无对应计划书",
            })
            continue

        # 追高：买入价 > 计划进场价 × 1.02
        if t.action == "buy" and plan.add_price and t.price > plan.add_price * 1.02:
            errors.append({
                "type": "追高",
                "stock_code": t.stock_code,
                "stock_name": t.stock_name,
                "date": trade_date,
                "detail": f"买入价 {t.price} 高于计划进场价 {plan.add_price} 的 2%",
            })

        # 乱止损/未按计划：卖出价高于计划止损价（没到止损线就卖了）
        if t.action == "sell" and plan.stop_price and t.price > plan.stop_price:
            errors.append({
                "type": "乱止损/未按计划",
                "stock_code": t.stock_code,
                "stock_name": t.stock_name,
                "date": trade_date,
                "detail": f"卖出价 {t.price} 高于计划止损价 {plan.stop_price}，未按计划执行",
            })

        # 逆势：买入当日大盘下跌 > 0.5%
        if t.action == "buy":
            bench = _benchmark_change(db, trade_date)
            if bench is not None and bench < -0.5:
                errors.append({
                    "type": "逆势",
                    "stock_code": t.stock_code,
                    "stock_name": t.stock_name,
                    "date": trade_date,
                    "detail": f"买入当日沪深300 下跌 {bench}%，逆势买入",
                })

    return errors


def analyze_holdings_risk(db: Session) -> list[dict]:
    """持仓风险：破位未走（最新价 < 计划止损价仍持仓）。"""
    risks = []
    records = db.query(Holding).order_by(Holding.trade_date.asc()).all()
    stock_map = {}
    for r in records:
        stock_map.setdefault(r.stock_code, []).append(r)

    for code, trades in stock_map.items():
        net_qty = 0
        for t in trades:
            net_qty += t.quantity if t.action == "buy" else -t.quantity
        if net_qty <= 0:
            continue
        plan = _latest_pool_plan(db, code)
        if not plan or not plan.stop_price:
            continue
        latest = get_latest_price(db, code)
        if latest is None:
            continue
        if latest < plan.stop_price:
            risks.append({
                "type": "破位未走",
                "stock_code": code,
                "stock_name": plan.stock_name,
                "detail": f"最新价 {latest} 已跌破计划止损价 {plan.stop_price}，仍持有 {net_qty} 股",
                "pct_below": round((latest - plan.stop_price) / plan.stop_price * 100, 2),
            })
    return risks
