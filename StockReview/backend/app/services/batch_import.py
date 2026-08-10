"""批量粘贴导入：文本 → 股票池记录（不依赖 LLM 的规则解析）。

支持格式（每行一条，空格/制表符/逗号分隔）：
  简式: 601138 工业富联 69.61
  全式: 601138 工业富联 69.61 up 80 65 4 AI算力,CPO
  带日期: 2026-08-08 601138 工业富联 69.61 up 80 65 4 AI算力
  带类型: funnel 601138 工业富联 69.61 ...
字段顺序: [池类型] [日期] 代码 名称 价格 [方向] [目标价] [止损价] [信心1-5] [标签]
"""

import re
from datetime import date, datetime
from sqlalchemy.orm import Session
from app.services.stock_pool import create_pool
from app.schemas.stock_pool import StockPoolCreate
from pydantic import ValidationError

POOL_TYPES = {"leader", "funnel", "watch"}
DIRECTIONS = {"up", "down", "shock"}


class BatchParseError(Exception):
    pass


def _is_date(s: str) -> bool:
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", s))


def _is_pool_type(s: str) -> bool:
    return s in POOL_TYPES


def parse_batch_text(text: str) -> list[dict]:
    """解析粘贴文本 → 股票池记录列表（含 source_line 定位）。"""
    records = []
    errors = []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for idx, line in enumerate(lines, start=1):
        # 优先按空白/制表符分隔（保留标签内的逗号）；仅当无空白且行内含逗号时按逗号分隔
        parts = [p for p in re.split(r"\s+", line) if p]
        if len(parts) < 3 and "," in line:
            parts = [p.strip() for p in line.split(",") if p.strip()]
        if len(parts) < 3:
            errors.append({"line": idx, "raw": line, "reason": "字段不足（至少：代码 名称 价格）"})
            continue
        i = 0
        pool_type = "funnel"
        add_date = date.today().strftime("%Y-%m-%d")
        if _is_pool_type(parts[i]):
            pool_type = parts[i]
            i += 1
        if i < len(parts) and _is_date(parts[i]):
            add_date = parts[i]
            i += 1
        if i + 2 >= len(parts):
            errors.append({"line": idx, "raw": line, "reason": "缺少代码/名称/价格"})
            continue
        stock_code = re.sub(r"\D", "", parts[i])
        if not re.fullmatch(r"\d{6}", stock_code):
            errors.append({"line": idx, "raw": line, "reason": f"股票代码非法: {parts[i]}"})
            continue
        stock_name = parts[i + 1]
        try:
            add_price = float(parts[i + 2].replace(",", ""))
        except ValueError:
            errors.append({"line": idx, "raw": line, "reason": f"价格非法: {parts[i + 2]}"})
            continue
        j = i + 3
        predict_direction = "up"
        target_price = stop_price = confidence = None
        tags = None
        if j < len(parts) and parts[j] in DIRECTIONS:
            predict_direction = parts[j]
            j += 1
        if j < len(parts):
            try:
                target_price = float(parts[j])
                j += 1
            except ValueError:
                pass
        if j < len(parts):
            try:
                stop_price = float(parts[j])
                j += 1
            except ValueError:
                pass
        if j < len(parts) and parts[j].isdigit() and 1 <= int(parts[j]) <= 5:
            confidence = int(parts[j])
            j += 1
        if j < len(parts):
            tags = parts[j]
        records.append({
            "pool_type": pool_type,
            "stock_code": stock_code,
            "stock_name": stock_name,
            "add_date": add_date,
            "add_price": add_price,
            "predict_direction": predict_direction,
            "target_price": target_price,
            "stop_price": stop_price,
            "confidence": confidence,
            "tags": tags,
            "source_line": idx,
        })
    return {"records": records, "errors": errors}


def preview_pool_records(records: list[dict]) -> dict:
    """校验（主板/方向/信心），返回 valid/rejected。"""
    valid, rejected = [], []
    for rec in records:
        code = rec["stock_code"]
        if not (code.startswith("60") or code.startswith("00")):
            rejected.append({**rec, "reason": f"非沪深主板({code})"})
            continue
        if rec.get("target_price") and rec["target_price"] <= 0:
            rejected.append({**rec, "reason": "目标价必须>0"})
            continue
        if rec.get("stop_price") and rec["stop_price"] <= 0:
            rejected.append({**rec, "reason": "止损价必须>0"})
            continue
        valid.append(rec)
    return {"valid": valid, "rejected": rejected}


def commit_pool_records(db: Session, records: list[dict], strategy_id: int = None) -> dict:
    """批量入股票池（复用 create_pool，自动回填历史价格）。"""
    imported, errors = 0, []
    for rec in records:
        try:
            create_pool(db, StockPoolCreate(
                pool_type=rec["pool_type"],
                stock_code=rec["stock_code"],
                stock_name=rec["stock_name"],
                add_date=rec["add_date"],
                add_price=rec["add_price"],
                predict_direction=rec["predict_direction"],
                target_price=rec.get("target_price"),
                stop_price=rec.get("stop_price"),
                confidence=rec.get("confidence"),
                tags=rec.get("tags"),
                reason=f"批量导入（{datetime.now().strftime('%Y-%m-%d %H:%M')}）",
            ))
            imported += 1
        except ValidationError as e:
            errors.append({**rec, "reason": str(e.errors()[0]["msg"])})
    return {"imported": imported, "errors": errors}
