from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import intraday_service

router = APIRouter()


@router.get("/snapshot")
def get_snapshot(db: Session = Depends(get_db)):
    """实时快照：行情 + 强度 + 预警（盘中页轮询）。"""
    try:
        return intraday_service.snapshot(db)
    except intraday_service.IntradayError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/node")
def record_node(node_label: str = Query(...), db: Session = Depends(get_db)):
    """记录节点快照（手动触发；自动由 scheduler 执行）。"""
    if node_label not in intraday_service.NODE_TIMES:
        raise HTTPException(status_code=400, detail=f"node_label 必须是 {intraday_service.NODE_TIMES}")
    try:
        return intraday_service.capture_node(db, node_label)
    except intraday_service.IntradayError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/nodes")
def list_nodes(date: str = Query(None), limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    return intraday_service.list_nodes(db, date, limit)
