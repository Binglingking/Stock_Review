"""盘中监控服务：腾讯实时行情（免费无注册）+ 强度评分 + 风控预警 + 节点快照。

- 行情源：qt.gtimg.cn（与 daily_sync.py 同源，盘中返回实时价）
- 强度评分：相对大盘 40% + 量能 30% + 均线多空 30%（资金/筹码数据源未接入，首版降级，预留权重）
- 预警：破位止损 / 移动止盈 / 低开≥3%（短线）/ 单票仓位超限
"""

import json
import re
import urllib.request
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.intraday_node import IntradayNode
from app.models.holding import Holding
from app.models.stock_pool import StockPool
from app.models.price_track import PriceTrack

# 腾讯接口字段索引
F_PRICE, F_PREV_CLOSE, F_OPEN = 3, 4, 5
F_CHANGE, F_CHANGE_PCT = 31, 32
F_HIGH, F_LOW = 33, 34
F_AMOUNT, F_TURNOVER = 37, 38
F_AMPLITUDE = 43
F_TOTAL_MV = 45

BENCHMARK = "000300"
NODE_TIMES = ["09:45", "10:30", "13:30", "14:30", "14:55"]


class IntradayError(Exception):
    pass


def _market_prefix(code: str) -> str:
    code = code.zfill(6)
    if code.startswith(("6", "9", "5")):
        return "sh"
    return "sz"


def fetch_quotes(stock_codes: list[str], include_benchmark: bool = True) -> dict:
    """批量拉实时行情。返回 {code: {price, prev_close, open, change, change_pct, high, low, amount, turnover, amplitude, total_mv, time}}。"""
    codes = sorted(set(str(c).zfill(6) for c in stock_codes if c))
    symbols = [f"{_market_prefix(c)}{c}" for c in codes]
    if include_benchmark:
        symbols.append(f"sh{BENCHMARK}")  # 沪深300 固定上海市场
    query = ",".join(symbols)
    url = f"http://qt.gtimg.cn/q={query}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=10).read().decode("gbk", errors="replace")
    except Exception as e:
        raise IntradayError(f"腾讯行情请求失败: {e}")

    quotes = {}
    for line in raw.strip().split(";"):
        line = line.strip()
        m = re.search(r'v_(\w+)="([^"]*)"', line)
        if not m:
            continue
        fields = m.group(2).split("~")
        if len(fields) < 50:
            continue
        code = fields[2].zfill(6)
        try:
            quotes[code] = {
                "name": fields[1],
                "price": float(fields[F_PRICE]),
                "prev_close": float(fields[F_PREV_CLOSE]),
                "open": float(fields[F_OPEN]),
                "change": float(fields[F_CHANGE]),
                "change_pct": float(fields[F_CHANGE_PCT]),
                "high": float(fields[F_HIGH]),
                "low": float(fields[F_LOW]),
                "amount": float(fields[F_AMOUNT]),       # 万元
                "turnover": float(fields[F_TURNOVER]),   # %
                "amplitude": float(fields[F_AMPLITUDE]),
                "total_mv": float(fields[F_TOTAL_MV]),   # 亿元
                "time": fields[30],
            }
        except (ValueError, IndexError):
            continue
    return quotes


def get_benchmark_change(quotes: dict) -> float:
    """沪深300 涨跌%。"""
    q = quotes.get(BENCHMARK)
    return q["change_pct"] if q else 0.0


# ==================== 均线 ====================
def _ma(db: Session, code: str, n: int, up_to_date: str = None) -> float | None:
    q = (
        db.query(PriceTrack)
        .filter(PriceTrack.stock_code == code)
        .order_by(PriceTrack.trade_date.desc())
        .limit(n * 3)
        .all()
    )
    closes = [r.close_price for r in q][:n]
    if len(closes) < n:
        return None
    return round(sum(closes) / n, 3)


def get_positions(db: Session) -> list[dict]:
    """当前持仓（净数量 > 0）：code/name/qty/cost。"""
    records = db.query(Holding).order_by(Holding.trade_date.asc()).all()
    stock_map = {}
    for r in records:
        stock_map.setdefault(r.stock_code, []).append(r)
    positions = []
    for code, trades in stock_map.items():
        total_cost, total_buy_qty, net_qty = 0.0, 0, 0
        for t in trades:
            if t.action == "buy":
                total_cost += t.price * t.quantity + t.fee
                total_buy_qty += t.quantity
                net_qty += t.quantity
            else:
                avg_cost = total_cost / total_buy_qty if total_buy_qty > 0 else 0
                total_cost -= avg_cost * t.quantity
                net_qty -= t.quantity
        if net_qty > 0 and total_buy_qty > 0:
            positions.append({
                "stock_code": code,
                "stock_name": trades[0].stock_name,
                "quantity": net_qty,
                "cost": round(total_cost / total_buy_qty, 3),
                "cost_value": round(total_cost, 2),
            })
    return positions


def _watch_pool(db: Session) -> list[dict]:
    """观察池：tracking 状态的股票池记录（含持仓中标的的计划价/止损/目标）。"""
    pools = db.query(StockPool).filter(StockPool.status == "tracking").all()
    pos_codes = {p["stock_code"] for p in get_positions(db)}
    seen = set()
    result = []
    for p in pools:
        if p.stock_code in seen:
            continue
        seen.add(p.stock_code)
        result.append({
            "stock_code": p.stock_code,
            "stock_name": p.stock_name,
            "add_price": p.add_price,
            "stop_price": p.stop_price,
            "target_price": p.target_price,
            "is_position": p.stock_code in pos_codes,
            "tags": p.tags,
        })
    # 补充持仓中但无池记录（用成本价做参考）
    for p in get_positions(db):
        if p["stock_code"] not in seen:
            seen.add(p["stock_code"])
            result.append({
                "stock_code": p["stock_code"],
                "stock_name": p["stock_name"],
                "add_price": p["cost"],
                "stop_price": None,
                "target_price": None,
                "is_position": True,
                "tags": None,
            })
    return result


# ==================== 强度评分 ====================
def strength_score(code: str, q: dict, benchmark_pct: float, db: Session,
                   main_flow_pct: float | None = None) -> dict:
    """五因子强度（0-100）：相对大盘30 + 量能20 + 均线20 + 资金20 + 筹码10。

    资金（主力净占比，来自东财快照）与筹码（成本分布）数据源异常时给中性分并标记，不影响总分有效性。
    """
    # 相对大盘 30：个股涨跌 - 大盘涨跌，[-3, +3]% → [0, 30]
    rel = q["change_pct"] - benchmark_pct
    rel_score = max(0, min(30, (rel + 3) / 6 * 30))

    # 量能 20：换手率 [0, 5]% → [0, 20]
    vol_score = max(0, min(20, q["turnover"] / 5 * 20))

    # 均线 20：现价 vs MA5/MA10/MA20
    ma_scores = []
    for n in (5, 10, 20):
        ma = _ma(db, code, n)
        if ma:
            ma_scores.append(1 if q["price"] >= ma else 0)
    ma_score = (sum(ma_scores) / len(ma_scores)) * 20 if ma_scores else 10

    # 资金 20：主力净占比 [-5, +5]% → [0, 20]；无数据中性 10
    if main_flow_pct is not None:
        fund_score = max(0, min(20, (main_flow_pct + 5) / 10 * 20))
        fund_note = None
    else:
        fund_score = 10.0
        fund_note = "资金数据源不可用，取中性分"

    # 筹码 10：成本分布数据源未接入，固定中性 5（V3.0 补全）
    chip_score = 5.0
    chip_note = "筹码数据源未接入，取中性分"

    total = round(rel_score + vol_score + ma_score + fund_score + chip_score, 1)
    if total >= 70:
        level = "强"
    elif total >= 45:
        level = "中"
    else:
        level = "弱"
    factors = {
        "relative_market": round(rel_score, 1),
        "volume": round(vol_score, 1),
        "ma": round(ma_score, 1),
        "fund": round(fund_score, 1),
        "chip": round(chip_score, 1),
    }
    return {
        "score": total,
        "level": level,
        "factors": factors,
        "notes": [n for n in (fund_note, chip_note) if n],
    }


# ==================== 风控预警 ====================
def compute_alerts(db: Session, quotes: dict, positions: list[dict]) -> list[dict]:
    alerts = []
    pools = _watch_pool(db)
    for item in pools:
        q = quotes.get(item["stock_code"])
        if not q or q["price"] <= 0:
            continue
        code, name = item["stock_code"], item["stock_name"]
        price, prev = q["price"], q["prev_close"]

        # 1) 破位止损（有止损价）
        stop = item["stop_price"]
        if stop and price < stop:
            alerts.append({
                "level": "danger", "type": "破位止损", "stock_code": code, "stock_name": name,
                "detail": f"现价 {price} 已跌破止损价 {stop}（{(price - stop) / stop * 100:.1f}%）",
            })

        # 2) 移动止盈（浮盈 >15% 启用：止盈线 = max(成本×1.1, 最高×0.93, MA5)）
        pos = next((p for p in positions if p["stock_code"] == code), None)
        if pos:
            cost = pos["cost"]
            profit_pct = (price - cost) / cost * 100
            if profit_pct > 15:
                ma5 = _ma(db, code, 5)
                ma5 = ma5 or price
                take_profit = max(cost * 1.1, q["high"] * 0.93, ma5)
                if price <= take_profit:
                    alerts.append({
                        "level": "warning", "type": "移动止盈触发", "stock_code": code, "stock_name": name,
                        "detail": f"浮盈 {profit_pct:.1f}% 已触发止盈，现价 {price} ≤ 止盈线 {take_profit}（max(成本×1.1, 最高×0.93, MA5)）",
                    })

        # 3) 低开 ≥3%（短线铁律：无条件止损）
        if prev > 0 and (q["open"] - prev) / prev * 100 <= -3:
            alerts.append({
                "level": "danger", "type": "低开≥3%", "stock_code": code, "stock_name": name,
                "detail": f"今开 {q['open']} 较昨收 {prev} 低开 {((q['open'] - prev) / prev * 100):.1f}%，触发无条件止损",
            })

    # 4) 单票仓位超限（持仓成本占比 >40%）
    if positions:
        total_cost = sum(p["cost_value"] for p in positions)
        for p in positions:
            ratio = p["cost_value"] / total_cost * 100 if total_cost else 0
            if ratio > 40:
                alerts.append({
                    "level": "warning", "type": "仓位超限", "stock_code": p["stock_code"], "stock_name": p["stock_name"],
                    "detail": f"单票成本占比 {ratio:.1f}% > 40% 上限",
                })
    return alerts


# ==================== 快照 / 节点 ====================
def _fund_flow_map() -> dict:
    """主力净占比映射 {code: main_flow_pct}。东财快照失败降级空 dict。"""
    try:
        from app.services.market_data import fetch_market_snapshot
        snapshot = fetch_market_snapshot()
        return {r["code"]: r["main_flow_pct"] for r in snapshot}
    except Exception:
        return {}


def snapshot(db: Session) -> dict:
    """实时快照：行情 + 强度 + 预警。"""
    positions = get_positions(db)
    watch = _watch_pool(db)
    codes = [w["stock_code"] for w in watch]
    quotes = fetch_quotes(codes)
    bench = get_benchmark_change(quotes)
    fund_map = _fund_flow_map()

    items = []
    for w in watch:
        q = quotes.get(w["stock_code"])
        if not q:
            continue
        strength = strength_score(w["stock_code"], q, bench, db,
                                  main_flow_pct=fund_map.get(w["stock_code"]))
        items.append({
            **w, "quote": q, "strength": strength,
        })
    items.sort(key=lambda x: x["is_position"], reverse=True)
    alerts = compute_alerts(db, quotes, positions)
    return {
        "captured_at": datetime.now().strftime("%H:%M:%S"),
        "benchmark_change_pct": bench,
        "items": items,
        "alerts": alerts,
        "positions": positions,
    }


def capture_node(db: Session, node_label: str) -> dict:
    """记录节点快照（5 节点自动 / 手动）。"""
    s = snapshot(db)
    if not s["items"]:
        raise IntradayError("当前无持仓/观察标的")
    now = datetime.now()
    # 同日同节点重复记录则覆盖
    day = now.strftime("%Y-%m-%d")
    row = (
        db.query(IntradayNode)
        .filter(IntradayNode.node_label == node_label,
                IntradayNode.capture_time.like(f"{day}%"))
        .first()
    )
    if row:
        row.capture_time = now.strftime("%Y-%m-%d %H:%M:%S")
        row.quotes_json = json.dumps(s, ensure_ascii=False)
        row.strengths_json = json.dumps([i["strength"] for i in s["items"]], ensure_ascii=False)
        row.alerts_json = json.dumps(s["alerts"], ensure_ascii=False)
        db.commit()
        return {"ok": True, "node": node_label, "mode": "updated"}
    db.add(IntradayNode(
        node_label=node_label,
        capture_time=now.strftime("%Y-%m-%d %H:%M:%S"),
        quotes_json=json.dumps(s, ensure_ascii=False),
        strengths_json=json.dumps([i["strength"] for i in s["items"]], ensure_ascii=False),
        alerts_json=json.dumps(s["alerts"], ensure_ascii=False),
    ))
    db.commit()
    return {"ok": True, "node": node_label, "mode": "created"}


def list_nodes(db: Session, date: str = None, limit: int = 50) -> list[dict]:
    q = db.query(IntradayNode).order_by(IntradayNode.capture_time.desc())
    if date:
        q = q.filter(IntradayNode.capture_time.like(f"{date}%"))
    rows = q.limit(limit).all()
    return [
        {"id": r.id, "node_label": r.node_label, "capture_time": r.capture_time,
         "alerts": json.loads(r.alerts_json) if r.alerts_json else [],
         "strengths": json.loads(r.strengths_json) if r.strengths_json else [],
         "quotes": json.loads(r.quotes_json) if r.quotes_json else None}
        for r in rows
    ]
