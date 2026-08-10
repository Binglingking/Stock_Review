from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import settings_service

router = APIRouter()


class SettingsUpdate(BaseModel):
    fee_rate: Optional[float] = None
    sync_hour: Optional[int] = None
    sync_minute: Optional[int] = None
    # AI 助手 LLM 配置（settings_service 支持，schema 白名单必须包含）
    llm_provider: Optional[str] = None
    llm_base_url: Optional[str] = None
    llm_api_key: Optional[str] = None
    llm_model: Optional[str] = None


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    return settings_service.get_settings(db)


@router.put("")
def update_settings(data: SettingsUpdate, db: Session = Depends(get_db)):
    try:
        return settings_service.update_settings(db, data.model_dump(exclude_none=True))
    except settings_service.SettingsServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/backup")
def backup(db: Session = Depends(get_db)):
    try:
        path = settings_service.export_backup(db)
    except settings_service.SettingsServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return FileResponse(path, filename="stockreview_backup.db", media_type="application/octet-stream")


@router.post("/restore")
async def restore(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.endswith(".db"):
        raise HTTPException(status_code=400, detail="请上传 .db 格式的备份文件")
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="上传文件为空")
    import tempfile, os
    fd, tmp = tempfile.mkstemp(suffix=".db")
    with os.fdopen(fd, "wb") as f:
        f.write(content)
    try:
        counts = settings_service.import_restore(db, tmp)
    except settings_service.SettingsServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        os.remove(tmp)
    return {"ok": True, "restored": counts}
