"""对账单导入服务：预览（不落库）→ 确认入库（去重）。"""

from sqlalchemy.orm import Session
from app.models.holding import Holding
from app.services.statement_parser import parse_statement


def _dup_key(rec) -> tuple:
    """兼容 dict 与 ORM 对象。"""
    if isinstance(rec, dict):
        return (rec["trade_date"], rec["stock_code"], rec["action"],
                round(rec["price"], 3), rec["quantity"], round(rec.get("fee", 0), 2))
    return (rec.trade_date, rec.stock_code, rec.action,
            round(rec.price, 3), rec.quantity, round(rec.fee or 0, 2))


def preview_records(db: Session, records: list[dict]) -> dict:
    """预览：标注重复/主板校验，不写入。"""
    existing = {_dup_key(r) for r in db.query(Holding).all()}
    validated = []
    duplicates = []
    rejected = []
    for rec in records:
        code = rec["stock_code"]
        if not (code.startswith("60") or code.startswith("00")):
            rejected.append({**rec, "reason": f"非沪深主板({code})，已跳过"})
            continue
        if _dup_key(rec) in existing:
            duplicates.append(rec)
            continue
        validated.append(rec)
    return {
        "total": len(records),
        "valid": len(validated),
        "duplicates": len(duplicates),
        "rejected": len(rejected),
        "records": validated,
        "duplicate_list": duplicates,
        "rejected_list": rejected,
    }


def commit_records(db: Session, records: list[dict], strategy_id: int = None) -> dict:
    """确认入库：写入 holding（含去重）。"""
    existing = {_dup_key(r) for r in db.query(Holding).all()}
    imported, skipped = 0, 0
    for rec in records:
        code = rec["stock_code"]
        if not (code.startswith("60") or code.startswith("00")):
            continue
        if _dup_key(rec) in existing:
            skipped += 1
            continue
        db.add(Holding(
            stock_code=code,
            stock_name=rec.get("stock_name", ""),
            action=rec["action"],
            trade_date=rec["trade_date"],
            price=rec["price"],
            quantity=rec["quantity"],
            fee=rec.get("fee", 0),
            note=rec.get("note") or "对账单导入",
            strategy_id=strategy_id,
        ))
        existing.add(_dup_key(rec))
        imported += 1
    db.commit()
    return {"imported": imported, "skipped": skipped}


def parse_file_to_records(path: str) -> list[dict]:
    """文件 → 统一记录（供 preview/commit 使用）。"""
    return parse_statement(path)
