from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import analytics

router = APIRouter()


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    return analytics.get_dashboard_stats(db)


@router.get("/strategy-winrate")
def strategy_winrate(db: Session = Depends(get_db)):
    return analytics.get_strategy_winrate(db)


@router.get("/sector-heatmap")
def sector_heatmap(db: Session = Depends(get_db)):
    return analytics.get_sector_heatmap(db)


@router.get("/monthly-trend")
def monthly_trend(db: Session = Depends(get_db)):
    return analytics.get_monthly_trend(db)


@router.get("/top-bottom")
def top_bottom(db: Session = Depends(get_db)):
    return analytics.get_top_bottom(db)


@router.get("/signal-analysis")
def signal_analysis(db: Session = Depends(get_db)):
    return analytics.get_signal_analysis(db)
