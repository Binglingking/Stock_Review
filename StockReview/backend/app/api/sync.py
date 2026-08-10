from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import price_sync
from app.schemas.sync import BatchImportRequest, BatchImportResult

router = APIRouter()


@router.post("/price")
def sync_prices(db: Session = Depends(get_db)):
    result = price_sync.sync_stock_prices(db)
    return result


@router.post("/backfill/{stock_code}")
def backfill(stock_code: str, start_date: str = Query("20240101"), db: Session = Depends(get_db)):
    return price_sync.backfill_stock(db, stock_code, start_date)


@router.get("/status")
def sync_status(db: Session = Depends(get_db)):
    from app.models.price_track import PriceTrack
    latest = db.query(PriceTrack).order_by(PriceTrack.trade_date.desc()).first()
    codes = price_sync.get_all_active_codes(db)
    return {
        "last_sync_date": latest.trade_date if latest else None,
        "active_stocks": len(codes),
    }


@router.post("/batch", response_model=BatchImportResult)
def batch_import(data: BatchImportRequest, db: Session = Depends(get_db)):
    return price_sync.batch_import(
        db,
        pool_records=data.pool_records,
        holding_records=data.holding_records,
        price_records=[r.model_dump() for r in data.price_records] if data.price_records else None,
    )
