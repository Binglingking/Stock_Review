from sqlalchemy.orm import Session
from app.models.stock_pool import StockPool
from app.models.holding import Holding
from app.utils.helpers import calc_tn_return, judge_hit, get_latest_price, get_prev_close, TN_PERIODS
from datetime import datetime

# 四维信号标签维度关键词（tags 以逗号分隔，含维度词即归入该维度）
SIGNAL_DIMENSIONS = {
    "trend": ["趋势"],
    "capital": ["资金"],
    "sector": ["板块"],
    "theme": ["题材", "外围"],
}
DIMENSION_LABELS = {"trend": "趋势", "capital": "资金", "sector": "板块", "theme": "题材"}


def _market_value_with_cost(db: Session) -> float:
    """当前持仓市值（按最新收盘价 × 净持仓）。"""
    records = db.query(Holding).order_by(Holding.trade_date.asc()).all()
    stock_map = {}
    for r in records:
        stock_map.setdefault(r.stock_code, []).append(r)

    total = 0.0
    for code, trades in stock_map.items():
        net_qty = 0
        total_cost = 0.0
        total_buy_qty = 0
        for t in trades:
            if t.action == "buy":
                total_cost += t.price * t.quantity + t.fee
                total_buy_qty += t.quantity
                net_qty += t.quantity
            elif t.action == "sell":
                avg_cost = total_cost / total_buy_qty if total_buy_qty > 0 else 0
                total_cost -= avg_cost * t.quantity
                net_qty -= t.quantity
        if net_qty > 0:
            price = get_latest_price(db, code)
            if price:
                total += price * net_qty
    return total


def _realized_pnl_total(db: Session) -> float:
    """全部历史已实现盈亏。"""
    records = db.query(Holding).order_by(Holding.trade_date.asc()).all()
    stock_map = {}
    for r in records:
        stock_map.setdefault(r.stock_code, []).append(r)

    total = 0.0
    for trades in stock_map.values():
        total_cost = 0.0
        total_buy_qty = 0
        for t in trades:
            if t.action == "buy":
                total_cost += t.price * t.quantity + t.fee
                total_buy_qty += t.quantity
            elif t.action == "sell":
                avg_cost = total_cost / total_buy_qty if total_buy_qty > 0 else 0
                total += (t.price - avg_cost) * t.quantity - t.fee
                total_cost -= avg_cost * t.quantity
    return total


def get_dashboard_stats(db: Session) -> dict:
    """4 张统计卡片：总资产 / 今日盈亏 / 累计胜率 / 跟踪中数量。

    - 总资产 = 当前持仓市值（简化口径）
    - 今日盈亏 = 当前持仓（最新收盘价 - 上一交易日收盘价）× 净持仓，按股票汇总
    - 累计胜率 = 股票池所有 T+N 周期命中数 / 有数据的判定数
    - 跟踪中 = status=tracking 的股票池记录数
    """
    records = db.query(Holding).order_by(Holding.trade_date.asc()).all()
    stock_map = {}
    for r in records:
        stock_map.setdefault(r.stock_code, []).append(r)

    total_market_value = 0.0
    today_pnl = 0.0
    for code, trades in stock_map.items():
        net_qty = 0
        total_cost = 0.0
        total_buy_qty = 0
        for t in trades:
            if t.action == "buy":
                total_cost += t.price * t.quantity + t.fee
                total_buy_qty += t.quantity
                net_qty += t.quantity
            elif t.action == "sell":
                avg_cost = total_cost / total_buy_qty if total_buy_qty > 0 else 0
                total_cost -= avg_cost * t.quantity
                net_qty -= t.quantity
        if net_qty <= 0:
            continue
        latest = get_latest_price(db, code)
        if not latest:
            continue
        total_market_value += latest * net_qty
        prev = get_prev_close(db, code, latest_date_of(db, code) or "9999-12-31")
        if prev:
            today_pnl += (latest - prev) * net_qty

    pools = db.query(StockPool).all()
    total_hit = 0
    total_with_data = 0
    tracking_count = 0
    for p in pools:
        if p.status == "tracking":
            tracking_count += 1
        for n, _ in TN_PERIODS:
            ret = calc_tn_return(db, p.stock_code, p.add_date, p.add_price, n)
            if ret is not None:
                total_with_data += 1
                if judge_hit(p.predict_direction, ret) == "hit":
                    total_hit += 1

    return {
        "total_assets": round(total_market_value, 2),
        "today_pnl": round(today_pnl, 2),
        "cumulative_win_rate": round(total_hit / total_with_data * 100, 1) if total_with_data > 0 else 0,
        "tracking_count": tracking_count,
    }


def latest_date_of(db: Session, stock_code: str) -> str | None:
    from app.models.price_track import PriceTrack
    from sqlalchemy import desc
    row = db.query(PriceTrack.trade_date).filter(PriceTrack.stock_code == stock_code).order_by(desc(PriceTrack.trade_date)).first()
    return row[0] if row else None


def get_strategy_winrate(db: Session) -> list[dict]:
    results = []
    for pool_type in ["leader", "funnel", "watch"]:
        pools = db.query(StockPool).filter(StockPool.pool_type == pool_type).all()
        if not pools:
            continue
        row = {"pool_type": pool_type}
        for n, label in TN_PERIODS:
            hit = 0
            total = 0
            for p in pools:
                ret = calc_tn_return(db, p.stock_code, p.add_date, p.add_price, n)
                if ret is not None:
                    total += 1
                    if judge_hit(p.predict_direction, ret) == "hit":
                        hit += 1
            row[f"{label}_rate"] = round(hit / total * 100, 1) if total > 0 else 0
        results.append(row)
    return results


def get_sector_heatmap(db: Session) -> list[dict]:
    pools = db.query(StockPool).filter(StockPool.tags.isnot(None)).all()
    sector_map = {}
    for p in pools:
        first_tag = p.tags.split(",")[0].strip() if p.tags else "未分类"
        ret = calc_tn_return(db, p.stock_code, p.add_date, p.add_price, 7)
        if ret is not None:
            sector_map.setdefault(first_tag, []).append(ret)

    result = []
    for sector, returns in sector_map.items():
        result.append({
            "sector": sector,
            "avg_return": round(sum(returns) / len(returns), 2),
            "count": len(returns),
        })
    return sorted(result, key=lambda x: x["avg_return"], reverse=True)


def get_monthly_trend(db: Session) -> list[dict]:
    """月度收益趋势：按月汇总已实现盈亏；最近月份叠加当前未实现盈亏（realized + unrealized）。"""
    records = db.query(Holding).order_by(Holding.trade_date.asc()).all()
    stock_map = {}
    for r in records:
        stock_map.setdefault(r.stock_code, []).append(r)

    monthly_pnl = {}
    unrealized_now = 0.0
    for code, trades in stock_map.items():
        total_cost = 0.0
        total_buy_qty = 0
        net_qty = 0
        for t in sorted(trades, key=lambda x: (x.trade_date, x.id)):
            if t.action == "buy":
                total_cost += t.price * t.quantity + t.fee
                total_buy_qty += t.quantity
                net_qty += t.quantity
            elif t.action == "sell":
                avg_cost = total_cost / total_buy_qty if total_buy_qty > 0 else 0
                pnl = (t.price - avg_cost) * t.quantity - t.fee
                month = t.trade_date[:7]
                monthly_pnl[month] = monthly_pnl.get(month, 0) + pnl
                total_cost -= avg_cost * t.quantity
                net_qty -= t.quantity
        if net_qty > 0:
            price = get_latest_price(db, code)
            if price and total_buy_qty > 0:
                avg_cost = total_cost / total_buy_qty
                unrealized_now += (price - avg_cost) * net_qty

    if unrealized_now:
        current_month = datetime.now().strftime("%Y-%m")
        monthly_pnl[current_month] = monthly_pnl.get(current_month, 0) + unrealized_now

    result = [{"month": m, "pnl": round(v, 2)} for m, v in sorted(monthly_pnl.items())]
    return result[-12:]


def get_top_bottom(db: Session, limit: int = 10) -> dict:
    pools = db.query(StockPool).all()
    items = []
    for p in pools:
        ret = calc_tn_return(db, p.stock_code, p.add_date, p.add_price, 7)
        if ret is not None:
            items.append({
                "stock_code": p.stock_code,
                "stock_name": p.stock_name,
                "return_rate": ret,
            })
    items.sort(key=lambda x: x["return_rate"], reverse=True)
    return {
        "top": items[:limit],
        "bottom": list(reversed(items[-limit:])),  # 最差在前（升序），与 Top 展示语义对应
    }


def get_signal_analysis(db: Session) -> dict:
    """四维信号分析：按信号维度（趋势/资金/板块/题材）统计 T+7 命中率。

    返回形如 { trend: 75.0, capital: 60.0, sector: 50.0, theme: 80.0 }
    """
    pools = db.query(StockPool).filter(StockPool.tags.isnot(None)).all()
    dimension_stats = {dim: {"hit": 0, "total": 0} for dim in SIGNAL_DIMENSIONS}
    for p in pools:
        tags = [t.strip() for t in p.tags.split(",") if t.strip()]
        matched = set()
        for tag in tags:
            for dim, keywords in SIGNAL_DIMENSIONS.items():
                if any(kw in tag for kw in keywords):
                    matched.add(dim)
        ret = calc_tn_return(db, p.stock_code, p.add_date, p.add_price, 7)
        if ret is None:
            continue
        is_hit = judge_hit(p.predict_direction, ret) == "hit"
        for dim in matched:
            dimension_stats[dim]["total"] += 1
            if is_hit:
                dimension_stats[dim]["hit"] += 1

    return {
        dim: round(stat["hit"] / stat["total"] * 100, 1) if stat["total"] > 0 else 0
        for dim, stat in dimension_stats.items()
    }
