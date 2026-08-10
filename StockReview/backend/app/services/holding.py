from sqlalchemy.orm import Session
from app.models.holding import Holding
from app.schemas.holding import HoldingCreate, HoldingUpdate
from app.utils.helpers import get_latest_price, get_price_on_nth_day, get_prev_close


class HoldingValidationError(Exception):
    """持仓业务校验错误（超卖、非法操作等），API 层转换为 400。"""


def get_all_holdings(db: Session) -> list[Holding]:
    return db.query(Holding).order_by(Holding.trade_date.desc(), Holding.id.desc()).all()


def _validate_sell(db: Session, stock_code: str, trade_date: str, quantity: int, exclude_id: int = None):
    """校验卖出是否超卖：截至该交易时点（含该笔之前的记录），累计可卖数量必须 >= 本次卖出数量。"""
    records = db.query(Holding).filter(Holding.stock_code == stock_code).order_by(Holding.trade_date.asc(), Holding.id.asc()).all()
    net = 0
    for r in records:
        if exclude_id is not None and r.id == exclude_id:
            continue
        if r.trade_date < trade_date or (r.trade_date == trade_date and (exclude_id is None or r.id < exclude_id)):
            net += r.quantity if r.action == "buy" else -r.quantity
    if quantity > net:
        raise HoldingValidationError(
            f"卖出数量超持仓：{stock_code} 截至 {trade_date} 可卖数量为 {net} 股，请求卖出 {quantity} 股"
        )


def create_holding(db: Session, data: HoldingCreate) -> Holding:
    if data.action not in ("buy", "sell"):
        raise HoldingValidationError(f"非法交易方向: {data.action}")
    if data.price <= 0:
        raise HoldingValidationError("成交价格必须大于 0")
    if data.quantity <= 0:
        raise HoldingValidationError("成交数量必须大于 0")
    if data.fee < 0:
        raise HoldingValidationError("手续费不能为负数")
    if data.action == "sell":
        _validate_sell(db, data.stock_code, data.trade_date, data.quantity)

    holding = Holding(**data.model_dump())
    db.add(holding)
    db.commit()
    db.refresh(holding)
    return holding


def update_holding(db: Session, holding_id: int, data: HoldingUpdate) -> Holding | None:
    holding = db.query(Holding).filter(Holding.id == holding_id).first()
    if not holding:
        return None

    updates = data.model_dump(exclude_unset=True)
    if "action" in updates and updates["action"] not in ("buy", "sell"):
        raise HoldingValidationError(f"非法交易方向: {updates['action']}")
    if updates.get("price", holding.price) <= 0:
        raise HoldingValidationError("成交价格必须大于 0")
    if updates.get("quantity", holding.quantity) <= 0:
        raise HoldingValidationError("成交数量必须大于 0")
    if updates.get("fee", holding.fee) < 0:
        raise HoldingValidationError("手续费不能为负数")

    new_action = updates.get("action", holding.action)
    new_date = updates.get("trade_date", holding.trade_date)
    new_code = updates.get("stock_code", holding.stock_code)
    new_qty = updates.get("quantity", holding.quantity)
    if new_action == "sell":
        _validate_sell(db, new_code, new_date, new_qty, exclude_id=holding_id)

    for key, value in updates.items():
        setattr(holding, key, value)
    db.commit()
    db.refresh(holding)
    return holding


def delete_holding(db: Session, holding_id: int) -> bool:
    holding = db.query(Holding).filter(Holding.id == holding_id).first()
    if not holding:
        return False
    db.delete(holding)
    db.commit()
    return True


def _replay_trades(db: Session, stock_code: str) -> dict:
    """逐条重放交易记录，采用严格移动加权成本法。

    - 买入: 成本余额 += 价格×数量 + 手续费；持仓数量 += 数量
    - 卖出: 按当前平均成本计算已实现盈亏；成本余额按比例扣减；持仓数量 -= 数量
    返回净持仓、平均成本、已实现盈亏等。
    """
    records = (
        db.query(Holding)
        .filter(Holding.stock_code == stock_code)
        .order_by(Holding.trade_date.asc(), Holding.id.asc())
        .all()
    )
    remaining_qty = 0
    remaining_cost = 0.0
    realized_pnl = 0.0
    last_sell_date = None
    last_sell_price = None
    for t in records:
        if t.action == "buy":
            remaining_cost += t.price * t.quantity + t.fee
            remaining_qty += t.quantity
        elif t.action == "sell":
            avg_cost = remaining_cost / remaining_qty if remaining_qty > 0 else 0
            realized_pnl += (t.price - avg_cost) * t.quantity - t.fee
            remaining_cost -= avg_cost * t.quantity
            remaining_qty -= t.quantity
            last_sell_date = t.trade_date
            last_sell_price = t.price

    avg_cost = remaining_cost / remaining_qty if remaining_qty > 0 else 0
    return {
        "remaining_qty": remaining_qty,
        "avg_cost": avg_cost,
        "remaining_cost": remaining_cost,
        "realized_pnl": realized_pnl,
        "last_sell_date": last_sell_date,
        "last_sell_price": last_sell_price,
        "stock_name": records[0].stock_name if records else "",
    }


def get_current_holdings(db: Session) -> list[dict]:
    codes = [code for (code,) in db.query(Holding.stock_code).distinct().all()]
    result = []
    for code in codes:
        info = _replay_trades(db, code)
        if info["remaining_qty"] <= 0:
            continue
        avg_cost = info["avg_cost"]
        current_price = get_latest_price(db, code)
        unrealized_pnl = (current_price - avg_cost) * info["remaining_qty"] if current_price else 0
        unrealized_pnl_pct = ((current_price - avg_cost) / avg_cost * 100) if current_price and avg_cost > 0 else 0
        market_value = current_price * info["remaining_qty"] if current_price else 0
        result.append({
            "stock_code": code,
            "stock_name": info["stock_name"],
            "net_qty": info["remaining_qty"],
            "avg_cost": round(avg_cost, 3),
            "current_price": current_price,
            "unrealized_pnl": round(unrealized_pnl, 2),
            "unrealized_pnl_pct": round(unrealized_pnl_pct, 2),
            "market_value": round(market_value, 2),
            "realized_pnl": round(info["realized_pnl"], 2),
        })
    return result


def get_closed_positions(db: Session) -> list[dict]:
    codes = [code for (code,) in db.query(Holding.stock_code).distinct().all()]
    result = []
    for code in codes:
        info = _replay_trades(db, code)
        if info["remaining_qty"] > 0 or info["last_sell_date"] is None:
            continue
        t7_price = get_price_on_nth_day(db, code, info["last_sell_date"], 7)
        t30_price = get_price_on_nth_day(db, code, info["last_sell_date"], 30)

        def verdict(price):
            if price is None or info["last_sell_price"] is None:
                return None
            # 清仓价后继续涨 → 卖飞；下跌 → 卖对；持平视为卖对（至少没亏）
            return "卖飞" if price > info["last_sell_price"] else "卖对"

        result.append({
            "stock_code": code,
            "stock_name": info["stock_name"],
            "sell_date": info["last_sell_date"],
            "sell_price": info["last_sell_price"],
            "avg_cost": round(info["avg_cost"], 3),
            "realized_pnl": round(info["realized_pnl"], 2),
            "t7_price": t7_price,
            "t7_verdict": verdict(t7_price),
            "t30_price": t30_price,
            "t30_verdict": verdict(t30_price),
        })
    return result


def get_holding_summary(db: Session) -> dict:
    current = get_current_holdings(db)
    total_market_value = sum(h["market_value"] for h in current)
    total_unrealized_pnl = sum(h["unrealized_pnl"] for h in current)

    codes = [code for (code,) in db.query(Holding.stock_code).distinct().all()]
    total_realized_pnl = 0.0
    total_invested = 0.0
    for code in codes:
        info = _replay_trades(db, code)
        total_realized_pnl += info["realized_pnl"]
        total_invested += info["remaining_cost"]

    total_assets = total_market_value + total_realized_pnl
    # 年化收益率：已实现盈亏 / 累计投入本金 × 100%（简化口径，按投资本金计）
    annualized_return = round(total_realized_pnl / total_invested * 100, 2) if total_invested > 0 else 0.0

    return {
        "total_market_value": round(total_market_value, 2),
        "total_unrealized_pnl": round(total_unrealized_pnl, 2),
        "total_realized_pnl": round(total_realized_pnl, 2),
        "annualized_return": annualized_return,
    }
