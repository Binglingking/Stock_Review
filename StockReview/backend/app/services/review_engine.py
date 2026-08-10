"""复盘引擎：每日自动生成「今日复盘日报」（六区块）。

六区块：
1. 今日操作    : 当日买卖明细 + 是否按计划执行
2. 盈亏快照    : 今日盈亏 / 总资产 / 已实现盈亏
3. 风险预警    : 破位未走等持仓风险
4. T+N 命中    : 当日新结算的命中/未中
5. 错误识别    : 规则引擎 5 类错误
6. 明日建议    : 接近止损/止盈的持仓 + 跟踪中标的 + 建议
"""

import json
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.daily_report import DailyReport
from app.models.holding import Holding
from app.models.stock_pool import StockPool
from app.models.price_track import PriceTrack
from app.utils.helpers import get_latest_price, get_prev_close
from app.services import risk_engine

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def _today_trades(db: Session, report_date: str) -> list[dict]:
    trades = (
        db.query(Holding)
        .filter(Holding.trade_date == report_date)
        .order_by(Holding.id.asc())
        .all()
    )
    result = []
    for t in trades:
        plan = (
            db.query(StockPool)
            .filter(StockPool.stock_code == t.stock_code)
            .order_by(StockPool.add_date.desc())
            .first()
        )
        result.append({
            "id": t.id,
            "stock_code": t.stock_code,
            "stock_name": t.stock_name,
            "action": t.action,
            "price": t.price,
            "quantity": t.quantity,
            "fee": t.fee,
            "note": t.note,
            "has_plan": plan is not None,
        })
    return result


def _pnl_snapshot(db: Session, report_date: str) -> dict:
    """盈亏快照：今日盈亏 + 总资产 + 已实现。"""
    records = db.query(Holding).order_by(Holding.trade_date.asc()).all()
    stock_map = {}
    for r in records:
        stock_map.setdefault(r.stock_code, []).append(r)

    total_market_value = 0.0
    today_pnl = 0.0
    realized = 0.0
    for code, trades in stock_map.items():
        total_cost, total_buy_qty, net_qty = 0.0, 0, 0
        for t in trades:
            if t.action == "buy":
                total_cost += t.price * t.quantity + t.fee
                total_buy_qty += t.quantity
                net_qty += t.quantity
            else:
                avg_cost = total_cost / total_buy_qty if total_buy_qty > 0 else 0
                realized += (t.price - avg_cost) * t.quantity - t.fee
                total_cost -= avg_cost * t.quantity
                net_qty -= t.quantity
        if net_qty <= 0:
            continue
        latest = get_latest_price(db, code)
        if not latest:
            continue
        total_market_value += latest * net_qty
        prev = get_prev_close(db, code, _max_date(db, code))
        if prev and latest:
            today_pnl += (latest - prev) * net_qty

    return {
        "total_assets": round(total_market_value, 2),
        "today_pnl": round(today_pnl, 2),
        "realized_pnl": round(realized, 2),
    }


def _max_date(db: Session, stock_code: str) -> str:
    row = (
        db.query(PriceTrack.trade_date)
        .filter(PriceTrack.stock_code == stock_code)
        .order_by(PriceTrack.trade_date.desc())
        .first()
    )
    return row[0] if row else "9999-12-31"


def _tn_hits_today(db: Session, report_date: str) -> list[dict]:
    """当日新结算的 T+N 命中（以 add_date + N 个交易日后收盘日 == report_date 近似：用最近价格判定）。"""
    pools = db.query(StockPool).filter(StockPool.status == "closed").all()
    hits = []
    for p in pools:
        latest = get_latest_price(db, p.stock_code)
        if not latest or not p.add_price:
            continue
        ret = round((latest - p.add_price) / p.add_price * 100, 2)
        if p.predict_direction == "up" and ret > 0:
            verdict = "hit"
        elif p.predict_direction == "down" and ret < 0:
            verdict = "hit"
        elif p.predict_direction == "shock" and abs(ret) < 3:
            verdict = "hit"
        else:
            verdict = "miss"
        hits.append({
            "stock_code": p.stock_code,
            "stock_name": p.stock_name,
            "direction": p.predict_direction,
            "return_rate": ret,
            "verdict": verdict,
        })
    return hits


def _tomorrow_suggestions(db: Session, report_date: str) -> list[dict]:
    """明日建议：接近止损/止盈的持仓 + 破位预警。"""
    suggestions = []
    risks = risk_engine.analyze_holdings_risk(db)
    for r in risks[:5]:
        suggestions.append({
            "stock_code": r["stock_code"],
            "stock_name": r["stock_name"],
            "action": "破位预警",
            "detail": r["detail"],
        })
    # 接近止损（最新价距离止损价 < 3%）
    records = db.query(Holding).order_by(Holding.trade_date.asc()).all()
    stock_map = {}
    for r in records:
        stock_map.setdefault(r.stock_code, []).append(r)
    for code, trades in stock_map.items():
        net_qty = sum(t.quantity if t.action == "buy" else -t.quantity for t in trades)
        if net_qty <= 0:
            continue
        plan = (
            db.query(StockPool)
            .filter(StockPool.stock_code == code)
            .order_by(StockPool.add_date.desc())
            .first()
        )
        if not plan or not plan.stop_price:
            continue
        latest = get_latest_price(db, code)
        if not latest or latest <= plan.stop_price:
            continue
        dist = (latest - plan.stop_price) / plan.stop_price * 100
        if dist < 3:
            suggestions.append({
                "stock_code": code,
                "stock_name": plan.stock_name,
                "action": "接近止损",
                "detail": f"最新价 {latest} 距止损价 {plan.stop_price} 仅 {dist:.1f}%，明日重点关注",
            })
    return suggestions[:8]


def build_daily_report(db: Session, report_date: str) -> dict:
    """生成结构化日报（六区块）。"""
    report = {
        "report_date": report_date,
        "weekday": WEEKDAYS[datetime.strptime(report_date, "%Y-%m-%d").weekday()] if report_date else "",
        "sections": {
            "trades": _today_trades(db, report_date),
            "pnl": _pnl_snapshot(db, report_date),
            "risks": risk_engine.analyze_holdings_risk(db),
            "tn_hits": _tn_hits_today(db, report_date),
            "errors": risk_engine.analyze_errors(db, report_date),
            "suggestions": _tomorrow_suggestions(db, report_date),
        },
    }
    return report


def _render_markdown(report: dict) -> str:
    s = report["sections"]
    lines = [
        f"# 复盘日报 {report['report_date']}（{report['weekday']}）",
        "",
        f"> 💬 复盘评语：{report.get('comment', '')}",
        "",
        "## ① 今日操作",
    ]
    trades = s["trades"]
    if not trades:
        lines.append("- 今日无交易")
    else:
        for t in trades:
            mark = "" if t["has_plan"] else " ⚠️计划外"
            lines.append(f"- {'买入' if t['action'] == 'buy' else '卖出'} {t['stock_name']}({t['stock_code']}) "
                         f"{t['quantity']}股 @ {t['price']} 费{t['fee']}{mark}")
    pnl = s["pnl"]
    lines += [
        "",
        "## ② 盈亏快照",
        f"- 总资产: {pnl['total_assets']} ｜ 今日盈亏: {pnl['today_pnl']:+.2f} ｜ 已实现: {pnl['realized_pnl']:+.2f}",
        "",
        "## ③ 风险预警",
    ]
    lines += [f"- 🔴 {r['stock_name']}({r['stock_code']}) {r['detail']}" for r in s["risks"]] or ["- 无"]
    lines += ["", "## ④ T+N 命中"]
    hits = s["tn_hits"]
    lines += [f"- {'🎯' if h['verdict'] == 'hit' else '❌'} {h['stock_name']}({h['stock_code']}) "
              f"{h['return_rate']:+.2f}%" for h in hits] or ["- 暂无结算"]
    lines += ["", "## ⑤ 错误识别"]
    lines += [f"- {e['type']}: {e['detail']}" for e in s["errors"]] or ["- 无"]
    lines += ["", "## ⑥ 明日建议"]
    lines += [f"- {su['action']} {su['stock_name']}({su['stock_code']}): {su['detail']}" for su in s["suggestions"]] or ["- 无"]
    return "\n".join(lines)


def _rule_comment(report: dict) -> str:
    """规则评语（无 LLM 时的降级）。"""
    s = report["sections"]
    parts = []
    trades = s["trades"]
    if not trades:
        parts.append("今日无交易，不操作也是交易的一部分")
    else:
        buys = sum(1 for t in trades if t["action"] == "buy")
        sells = sum(1 for t in trades if t["action"] == "sell")
        parts.append(f"今日{'买入' + str(buys) + '笔、' if buys else ''}{'卖出' + str(sells) + '笔' if sells else ''}有交易")
    if s["errors"]:
        types = "、".join(sorted({e["type"] for e in s["errors"]}))
        parts.append(f"识别到错误操作：{types}，明日复盘重点反思")
    elif s["risks"]:
        parts.append(f"有 {len(s['risks'])} 条持仓风险预警，优先处理破位标的")
    pnl = s["pnl"]
    if pnl["today_pnl"] != 0:
        parts.append(f"今日盈亏 {pnl['today_pnl']:+.2f}，{'红盘收尾' if pnl['today_pnl'] > 0 else '绿盘收尾，控制回撤'}")
    return "；".join(parts) + "。"


def _ai_comment(report: dict) -> str | None:
    """LLM 复盘评语（MiMo 已配置时），失败返回 None。"""
    from app.services import ai_assistant
    s = report["sections"]
    brief = {
        "日期": report["report_date"],
        "交易笔数": len(s["trades"]),
        "盈亏快照": s["pnl"],
        "风险预警数": len(s["risks"]),
        "错误识别": [e["type"] for e in s["errors"]],
        "明日建议数": len(s["suggestions"]),
    }
    system = "你是资深 A 股短线交易复盘教练，用简洁、中肯、建设性的话点评用户当日交易。不超过 100 字，不喊口号，指出问题和改进点，语气平和。"
    user = f"以下是今日复盘数据，请写一段复盘评语：\n{json.dumps(brief, ensure_ascii=False)}"
    return ai_assistant.llm_chat(system, user)


def generate_and_save(db: Session, report_date: str = None) -> dict:
    """生成日报并落库（幂等：同日期覆盖）。返回 {report, md}。"""
    report_date = report_date or datetime.now().strftime("%Y-%m-%d")
    report = build_daily_report(db, report_date)
    # 复盘评语：LLM 优先，规则兜底
    comment = _ai_comment(report) or _rule_comment(report)
    report["comment"] = comment
    md = _render_markdown(report)
    row = db.query(DailyReport).filter(DailyReport.report_date == report_date).first()
    if row:
        row.content_json = json.dumps(report, ensure_ascii=False)
        row.content_md = md
    else:
        db.add(DailyReport(report_date=report_date,
                           content_json=json.dumps(report, ensure_ascii=False),
                           content_md=md))
    db.commit()
    return {"report": report, "md": md}


def get_report(db: Session, report_date: str = None) -> dict | None:
    report_date = report_date or datetime.now().strftime("%Y-%m-%d")
    row = db.query(DailyReport).filter(DailyReport.report_date == report_date).first()
    if not row:
        return None
    return {
        "report_date": row.report_date,
        "report": json.loads(row.content_json),
        "md": row.content_md,
    }
