"""策略筛选引擎：读 strategy.conditions 跑全市场扫描 → 候选池。

数据源：东财全市场快照（market_data.fetch_market_snapshot，带主力净流入）。
调度：active 策略按 schedule 触发（如 S1 涨停隔夜 schedule=14:00），支持手动。
"""

import json
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.strategy import Strategy
from app.models.screening_result import ScreeningResult
from app.services import market_data
from app.services.market_data import MarketDataError

RESULT_LIMIT = 20  # 每策略保留前 N


class ScreenerError(Exception):
    pass


def _fmt(v, unit=""):
    return f"{v:g}{unit}"


def _passes(item: dict, field: str, op: str, value) -> bool:
    """单条件是否满足（普通条件，and 语义）。"""
    if field == "market_cap":
        cap = item["mcap"] / 1e8
        return cap <= value if op == "lte" else False
    if field == "amount":
        return item["amount"] >= value if op == "gte" else False
    if field == "turnover":
        return item["turnover"] >= value if op == "gte" else False
    if field == "main_flow":
        return item["main_flow"] >= value if op == "gte" else False
    return True  # 未知字段不阻塞


def _pattern_hits(item: dict, patterns: list) -> list[str]:
    """形态条件（或语义，至少命中一个）。"""
    hits = []
    if "涨停" in patterns and item["change_pct"] >= 9.5:
        hits.append("涨停")
    if "倍量活跃" in patterns and item["change_pct"] >= 5 and item["main_flow"] > 0:
        hits.append("倍量活跃")
    return hits


def _match_item(item: dict, filters: list) -> list[str]:
    """条件求值（普通条件 and + pattern 或），全部满足返回命中标签，否则空列表。"""
    # 主板防御（快照层已过滤，mock/其他来源兜底）
    code = str(item.get("code", "")).zfill(6)
    if not (code.startswith("60") or code.startswith("00")):
        return []
    matched = []
    patterns = []
    for f in filters:
        field, op, value = f.get("field"), f.get("op"), f.get("value")
        if field == "board":
            continue  # 快照已按主板过滤
        if field == "pattern":
            patterns.extend(value or [])
            continue
        if _passes(item, field, op, value):
            if field == "market_cap":
                matched.append(f"市值≤{value}亿")
            elif field == "amount":
                matched.append(f"成交≥{value/1e4:.0f}万")
            elif field == "turnover":
                matched.append(f"换手≥{value}%")
            elif field == "main_flow":
                matched.append(f"主力净流入≥{value:.0f}万")
        else:
            return []  # and 语义：任一不满足即排除

    if patterns:
        hits = _pattern_hits(item, patterns)
        if not hits:
            return []
        matched.extend(hits)
    return matched


def _extract_filters(strategy: Strategy) -> list[dict]:
    if not strategy.conditions:
        return []
    try:
        cond = json.loads(strategy.conditions)
    except json.JSONDecodeError:
        return []
    return cond.get("filters") or []


def run_screening(db: Session, strategy: Strategy, force_refresh: bool = False) -> dict:
    """执行单个策略筛选。返回 {strategy_id, date, total_scanned, candidates}。"""
    filters = _extract_filters(strategy)
    if not filters:
        raise ScreenerError(f"策略「{strategy.name}」未配置筛选条件")

    try:
        snapshot = market_data.fetch_market_snapshot(force=force_refresh)
    except MarketDataError as e:
        raise ScreenerError(str(e))

    run_date = datetime.now().strftime("%Y-%m-%d")
    candidates = []
    for item in snapshot:
        matched = _match_item(item, filters)
        if matched:
            score = len(matched) * 10 + min(item["change_pct"], 10)
            candidates.append({
                "stock_code": item["code"],
                "stock_name": item["name"],
                "price": _fmt(item["price"]),
                "change_pct": _fmt(item["change_pct"], "%"),
                "turnover": _fmt(item["turnover"], "%"),
                "amount": _fmt(item["amount"] / 1e4, "万"),
                "mcap": _fmt(item["mcap"] / 1e8, "亿"),
                "main_flow": _fmt(item["main_flow"] / 1e4, "万"),
                "matched_rules": ",".join(matched),
                "score": score,
            })

    candidates.sort(key=lambda x: x["score"], reverse=True)
    top = candidates[:RESULT_LIMIT]

    # 同日同策略覆盖写入
    db.query(ScreeningResult).filter(
        ScreeningResult.strategy_id == strategy.id,
        ScreeningResult.run_date == run_date,
    ).delete(synchronize_session=False)
    for c in top:
        db.add(ScreeningResult(
            strategy_id=strategy.id, run_date=run_date,
            stock_code=c["stock_code"], stock_name=c["stock_name"],
            price=c["price"], change_pct=c["change_pct"], turnover=c["turnover"],
            amount=c["amount"], mcap=c["mcap"], main_flow=c["main_flow"],
            matched_rules=c["matched_rules"],
        ))
    db.commit()
    return {"strategy_id": strategy.id, "strategy_name": strategy.name, "run_date": run_date,
            "total_scanned": len(snapshot), "candidates": len(top), "top": top}


def run_strategy_by_id(db: Session, strategy_id: int, force: bool = False) -> dict:
    s = db.query(Strategy).filter(Strategy.id == strategy_id).first()
    if not s:
        raise ScreenerError("策略不存在")
    if s.status != "active":
        raise ScreenerError("仅 active 策略可执行筛选")
    return run_screening(db, s, force_refresh=force)


def run_scheduled(db: Session, schedule: str) -> list[dict]:
    """跑所有匹配 schedule 且 active 的策略。"""
    strategies = db.query(Strategy).filter(
        Strategy.status == "active", Strategy.schedule == schedule
    ).all()
    results = []
    for s in strategies:
        try:
            results.append(run_screening(db, s))
        except ScreenerError as e:
            results.append({"strategy_id": s.id, "strategy_name": s.name, "error": str(e)})
    return results


def list_results(db: Session, date: str = None, strategy_id: int = None, limit: int = 50) -> list[dict]:
    q = db.query(ScreeningResult).order_by(ScreeningResult.id.desc())
    if date:
        q = q.filter(ScreeningResult.run_date == date)
    if strategy_id:
        q = q.filter(ScreeningResult.strategy_id == strategy_id)
    rows = q.limit(limit).all()
    return [
        {"id": r.id, "strategy_id": r.strategy_id, "run_date": r.run_date,
         "stock_code": r.stock_code, "stock_name": r.stock_name, "price": r.price,
         "change_pct": r.change_pct, "turnover": r.turnover, "amount": r.amount,
         "mcap": r.mcap, "main_flow": r.main_flow, "matched_rules": r.matched_rules}
        for r in rows
    ]
