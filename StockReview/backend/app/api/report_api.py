from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import review_engine

router = APIRouter()


@router.get("/daily")
def get_daily_report(report_date: str = Query(None), db: Session = Depends(get_db)):
    """获取日报：已有则读库，没有则自动生成。"""
    existing = review_engine.get_report(db, report_date)
    if existing:
        return {"source": "cached", **existing}
    result = review_engine.generate_and_save(db, report_date)
    return {"source": "generated", **result}


@router.post("/generate")
def generate_report(report_date: str = Query(None), db: Session = Depends(get_db)):
    """手动触发日报生成（覆盖当日）。"""
    result = review_engine.generate_and_save(db, report_date)
    return result


@router.get("/list")
def list_reports(limit: int = Query(30, ge=1, le=200), db: Session = Depends(get_db)):
    """历史日报列表（日期倒序）。"""
    from app.models.daily_report import DailyReport
    rows = (
        db.query(DailyReport)
        .order_by(DailyReport.report_date.desc())
        .limit(limit)
        .all()
    )
    return [{"report_date": r.report_date, "created_at": r.created_at} for r in rows]
