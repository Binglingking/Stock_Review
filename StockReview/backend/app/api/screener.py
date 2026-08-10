from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import screener

router = APIRouter()


@router.post("/run/{strategy_id}")
def run_screening(strategy_id: int, force: bool = Query(False), db: Session = Depends(get_db)):
    """手动触发策略筛选。"""
    try:
        return screener.run_strategy_by_id(db, strategy_id, force=force)
    except screener.ScreenerError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/results")
def list_results(date: str = Query(None), strategy_id: int = Query(None),
                 limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    return screener.list_results(db, date, strategy_id, limit)


@router.post("/scheduled/{schedule}")
def run_scheduled(schedule: str, db: Session = Depends(get_db)):
    """按 schedule 触发（14:00 等）。"""
    return screener.run_scheduled(db, schedule)
