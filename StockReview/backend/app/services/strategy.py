import json
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.strategy import Strategy
from app.services.strategy_presets import PRESET_TEMPLATES
from app.utils.helpers import calc_tn_return, judge_hit

VALID_STATUS = ("draft", "active", "paused", "archived", "deleted")
VALID_SYSTEMS = ("mainline", "tactical", "custom")
VALID_CATEGORIES = ("buy", "sell", "environment", "risk", "review")


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def to_dict(s: Strategy) -> dict:
    return {
        "id": s.id,
        "name": s.name,
        "system": s.system,
        "category": s.category,
        "template_key": s.template_key,
        "version": s.version,
        "source": s.source,
        "status": s.status,
        "description": s.description,
        "conditions": json.loads(s.conditions) if s.conditions else None,
        "risk": json.loads(s.risk) if s.risk else None,
        "schedule": s.schedule,
        "superseded_by": s.superseded_by,
        "enabled_from": s.enabled_from,
        "archived_at": s.archived_at,
        "created_at": s.created_at,
    }


def seed_presets(db: Session) -> int:
    """幂等落库预设模板：template_key 已存在则跳过。返回新增数。"""
    added = 0
    for tpl in PRESET_TEMPLATES:
        exists = db.query(Strategy).filter(Strategy.template_key == tpl["template_key"]).first()
        if exists:
            continue
        s = Strategy(
            name=tpl["name"],
            system=tpl["system"],
            category=tpl["category"],
            template_key=tpl["template_key"],
            version=1,
            source="preset",
            status="draft",
            description=tpl["description"],
            conditions=json.dumps(tpl["conditions"], ensure_ascii=False),
            risk=json.dumps(tpl["risk"], ensure_ascii=False) if tpl["risk"] else None,
            schedule=tpl["schedule"],
            created_at=_now_str(),
        )
        db.add(s)
        added += 1
    db.commit()
    return added


def list_strategies(db: Session, system: str = None, category: str = None,
                    status: str = None, source: str = None) -> list[dict]:
    query = db.query(Strategy).filter(Strategy.status != "deleted")
    if system:
        query = query.filter(Strategy.system == system)
    if category:
        query = query.filter(Strategy.category == category)
    if status:
        query = query.filter(Strategy.status == status)
    if source:
        query = query.filter(Strategy.source == source)
    strategies = query.order_by(Strategy.id.asc()).all()
    return [to_dict(s) for s in strategies]


def get_strategy(db: Session, strategy_id: int) -> Strategy | None:
    return db.query(Strategy).filter(Strategy.id == strategy_id).first()


def create_custom_strategy(db: Session, data: dict) -> Strategy:
    """创建自定义策略；from_template_id 时复制模板为自定义并升版本。"""
    if data.get("from_template_id"):
        tpl = get_strategy(db, data["from_template_id"])
        if not tpl:
            raise ValueError("模板不存在")
        latest = (
            db.query(Strategy)
            .filter(Strategy.template_key == tpl.template_key)
            .order_by(Strategy.version.desc())
            .first()
        )
        new_version = (latest.version + 1) if latest else 1
        s = Strategy(
            name=data.get("name") or f"{tpl.name} v{new_version}",
            system=data.get("system") or tpl.system,
            category=data.get("category") or tpl.category,
            template_key=tpl.template_key,
            version=new_version,
            source="custom",
            status="draft",
            description=data.get("description") or tpl.description,
            conditions=json.dumps(data.get("conditions") or json.loads(tpl.conditions), ensure_ascii=False),
            risk=json.dumps(data.get("risk") or (json.loads(tpl.risk) if tpl.risk else {}), ensure_ascii=False),
            schedule=data.get("schedule") or tpl.schedule,
            superseded_by=None,
            created_at=_now_str(),
        )
        # 原策略（同 key 最新版本）标记被替代，形成版本链
        db.add(s)
        db.flush()  # 先 flush 获取 s.id
        if latest and latest.version < new_version:
            latest.superseded_by = s.id
        db.commit()
        db.refresh(s)
        return s

    s = Strategy(
        name=data["name"],
        system=data.get("system") or "custom",
        category=data.get("category") or "buy",
        version=1,
        source="custom",
        status="draft",
        description=data.get("description"),
        conditions=json.dumps(data.get("conditions") or {"filters": [], "logic": "and"}, ensure_ascii=False),
        risk=json.dumps(data.get("risk") or {}, ensure_ascii=False),
        schedule=data.get("schedule") or "manual",
        created_at=_now_str(),
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def update_strategy(db: Session, strategy_id: int, data: dict) -> Strategy | None:
    s = get_strategy(db, strategy_id)
    if not s:
        return None
    if "name" in data:
        s.name = data["name"]
    if "description" in data:
        s.description = data["description"]
    if "conditions" in data:
        s.conditions = json.dumps(data["conditions"], ensure_ascii=False)
    if "risk" in data:
        s.risk = json.dumps(data["risk"], ensure_ascii=False)
    if "schedule" in data:
        s.schedule = data["schedule"]
    db.commit()
    db.refresh(s)
    return s


def set_status(db: Session, strategy_id: int, status: str) -> Strategy | None:
    """状态流转：activate/pause/archive/delete；预设模板禁止 delete，只能 archive。"""
    if status not in VALID_STATUS:
        raise ValueError(f"非法状态: {status}")
    s = get_strategy(db, strategy_id)
    if not s:
        return None
    if status == "deleted" and s.source == "preset":
        raise ValueError("预设模板不可删除，请使用归档")
    s.status = status
    if status == "active":
        s.enabled_from = _today_str()
    if status == "archived":
        s.archived_at = _now_str()
    if status == "draft":
        s.enabled_from = None
        s.archived_at = None
    db.commit()
    db.refresh(s)
    return s


def delete_physical(db: Session, strategy_id: int) -> bool:
    """物理删除自定义策略。"""
    s = get_strategy(db, strategy_id)
    if not s:
        return False
    db.delete(s)
    db.commit()
    return True


# ==================== 双口径验证 ====================

def _metrics_from_pool(db: Session, strategy_id: int) -> dict:
    """口径A：入池 T+N 命中验证（基于 stock_pool.strategy_id 关联）。"""
    from app.models.stock_pool import StockPool
    pools = db.query(StockPool).filter(StockPool.strategy_id == strategy_id).all()
    total_hit, total_judged = 0, 0
    per_period = {}
    for p in pools:
        for n, label in [(1, "t1"), (3, "t3"), (7, "t7"), (30, "t30")]:
            ret = calc_tn_return(db, p.stock_code, p.add_date, p.add_price, n)
            if ret is None:
                continue
            total_judged += 1
            hit = judge_hit(p.predict_direction, ret) == "hit"
            if hit:
                total_hit += 1
            per_period.setdefault(label, {"hit": 0, "total": 0})
            per_period[label]["total"] += 1
            if hit:
                per_period[label]["hit"] += 1
    return {
        "mode": "pool_tn",
        "samples": len(pools),
        "judged": total_judged,
        "win_rate": round(total_hit / total_judged * 100, 1) if total_judged else 0,
        "per_period": {k: {"hit": v["hit"], "total": v["total"],
                           "rate": round(v["hit"] / v["total"] * 100, 1) if v["total"] else 0}
                       for k, v in per_period.items()},
    }


def _metrics_from_holding(db: Session, strategy_id: int) -> dict:
    """口径B：实际持仓盈亏验证（基于 holding.strategy_id 关联，移动加权成本口径）。"""
    from app.models.holding import Holding
    records = db.query(Holding).filter(Holding.strategy_id == strategy_id).order_by(Holding.trade_date.asc()).all()
    if not records:
        return {"mode": "holding_pnl", "samples": 0, "win_rate": 0, "total_pnl": 0,
                "avg_win": 0, "avg_loss": 0, "profit_loss_ratio": 0, "note": "该策略暂无持仓记录"}
    stock_map = {}
    for r in records:
        stock_map.setdefault(r.stock_code, []).append(r)

    closed_trades = []  # 已实现盈亏（每笔卖出）
    wins, losses = [], []
    for code, trades in stock_map.items():
        total_cost, total_buy_qty = 0.0, 0
        for t in trades:
            if t.action == "buy":
                total_cost += t.price * t.quantity + t.fee
                total_buy_qty += t.quantity
            elif t.action == "sell":
                avg_cost = total_cost / total_buy_qty if total_buy_qty > 0 else 0
                pnl = (t.price - avg_cost) * t.quantity - t.fee
                closed_trades.append(pnl)
                if pnl >= 0:
                    wins.append(pnl)
                else:
                    losses.append(pnl)
                total_cost -= avg_cost * t.quantity
                total_buy_qty -= t.quantity

    if not closed_trades:
        return {"mode": "holding_pnl", "samples": 0, "win_rate": 0, "total_pnl": 0,
                "avg_win": 0, "avg_loss": 0, "profit_loss_ratio": 0, "note": "该策略暂无已平仓交易"}

    win_rate = round(len(wins) / len(closed_trades) * 100, 1)
    avg_win = round(sum(wins) / len(wins), 2) if wins else 0
    avg_loss = round(sum(losses) / len(losses), 2) if losses else 0
    plr = round(avg_win / abs(avg_loss), 2) if avg_loss else 0
    total_pnl = round(sum(closed_trades), 2)
    expected = round(win_rate / 100 * avg_win + (1 - win_rate / 100) * avg_loss, 2)
    return {
        "mode": "holding_pnl",
        "samples": len(closed_trades),
        "win_rate": win_rate,
        "total_pnl": total_pnl,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "profit_loss_ratio": plr,
        "expected_value": expected,
    }


def get_validation(db: Session, strategy_id: int) -> dict:
    """双口径验证：口径A 入池 T+N 命中 + 口径B 实际持仓盈亏。"""
    pool_metrics = _metrics_from_pool(db, strategy_id)
    holding_metrics = _metrics_from_holding(db, strategy_id)
    return {"strategy_id": strategy_id, "pool_tn": pool_metrics, "holding_pnl": holding_metrics}


def get_validation_summary(db: Session, system: str = None, status: str = None) -> list[dict]:
    """验证看板：全部策略双口径指标汇总（按 id 排序）。"""
    strategies = list_strategies(db, system=system, status=status)
    summary = []
    for s in strategies:
        v = get_validation(db, s["id"])
        summary.append({
            "id": s["id"],
            "name": s["name"],
            "system": s["system"],
            "category": s["category"],
            "template_key": s["template_key"],
            "version": s["version"],
            "source": s["source"],
            "status": s["status"],
            "schedule": s["schedule"],
            "pool_tn": v["pool_tn"],
            "holding_pnl": v["holding_pnl"],
        })
    return summary
