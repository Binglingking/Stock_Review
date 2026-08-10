from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import ai_assistant

router = APIRouter()


class ChatRequest(BaseModel):
    text: str = None


class ConfirmRequest(BaseModel):
    intent: str
    params: dict = None
    text: Optional[str] = None  # 变更后的最终指令（可选）


@router.post("/chat")
def chat(data: ChatRequest, db: Session = Depends(get_db)):
    """自然语言 → 意图 + 提案卡（不执行）。"""
    if not data.text or not data.text.strip():
        raise HTTPException(status_code=400, detail="请输入指令")
    result = ai_assistant.parse_intent(data.text.strip(), db)
    result["llm_mode"] = ai_assistant.llm_enabled()
    return result


@router.post("/confirm")
def confirm(data: ConfirmRequest, db: Session = Depends(get_db)):
    """确认提案并执行。"""
    result = ai_assistant.execute(data.intent, data.params or {}, db)
    return result


@router.get("/config")
def assistant_config():
    cfg = ai_assistant.llm_config()
    return {
        "enabled": ai_assistant.llm_enabled(),
        "provider": cfg["provider"],
        "model": cfg["model"],
        "base_url": cfg["base_url"],
        "has_key": bool(cfg["api_key"]),
    }
