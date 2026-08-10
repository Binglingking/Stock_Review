from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import import_service
from app.services.statement_parser import ParseError

router = APIRouter()


class CommitRequest(BaseModel):
    records: list[dict]
    strategy_id: Optional[int] = None


@router.post("/preview")
async def preview_statement(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """上传交割单文件 → 解析 + 预览（不落库）。返回有效/重复/被拒记录。"""
    fname = file.filename or "upload"
    ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else ""
    if ext not in ("xlsx", "csv", "txt"):
        raise HTTPException(status_code=400, detail="仅支持 .xlsx / .csv / .txt 文件")
    content = await file.read()
    import os
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False, suffix=f".{ext}") as tmp:
        tmp.write(content)
        tmp_path = tmp.name
    try:
        records = import_service.parse_file_to_records(tmp_path)
    except ParseError as e:
        raise HTTPException(status_code=400, detail=f"解析失败: {e}")
    finally:
        os.unlink(tmp_path)
    if not records:
        return {"total": 0, "valid": 0, "duplicates": 0, "rejected": 0,
                "records": [], "duplicate_list": [], "rejected_list": [],
                "message": "未解析到有效交易记录，请检查文件列名（需含：成交日期/证券代码/证券名称/买卖标志/成交价格/成交数量）"}
    result = import_service.preview_records(db, records)
    return result


@router.post("/commit")
def commit_statement(data: CommitRequest, db: Session = Depends(get_db)):
    """确认入库：records 来自 preview 返回的 valid 列表。"""
    if not data.records:
        raise HTTPException(status_code=400, detail="records 不能为空")
    result = import_service.commit_records(db, data.records, strategy_id=data.strategy_id)
    return result


@router.get("/inbox-status")
def inbox_status():
    from app.services import watchdog_service
    return {
        "watching": watchdog_service._observer is not None,
        "inbox_dir": watchdog_service.INBOX_DIR,
        "log_file": watchdog_service.LOG_FILE,
    }


class PoolTextRequest(BaseModel):
    text: str


class PoolRecordsRequest(BaseModel):
    records: list[dict]


@router.post("/pool-preview")
def pool_text_preview(data: PoolTextRequest):
    """粘贴文本 → 解析 + 校验（不落库）。"""
    from app.services.batch_import import parse_batch_text, preview_pool_records
    parsed = parse_batch_text(data.text)
    checked = preview_pool_records(parsed["records"])
    return {**checked, "parse_errors": parsed["errors"], "total": len(parsed["records"])}


@router.post("/pool-commit")
def pool_records_commit(data: PoolRecordsRequest, db: Session = Depends(get_db)):
    """确认批量入池。"""
    from app.services.batch_import import commit_pool_records
    return commit_pool_records(db, data.records)
