from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db, SessionLocal
from app.schemas.stock_pool import StockPoolCreate, StockPoolUpdate, StockPoolResponse
from app.services import stock_pool as pool_service
import threading

router = APIRouter()


def _async_backfill(stock_code: str):
    """后台线程回填历史价格，失败静默（可在设置页手动重试）。"""
    db = SessionLocal()
    try:
        from app.services.price_sync import backfill_stock
        backfill_stock(db, stock_code, start_date="20240101")
    except Exception:
        pass
    finally:
        db.close()


@router.get("", response_model=list[StockPoolResponse])
def list_pool(
    pool_type: str = Query(None),
    status: str = Query(None),
    search: str = Query(None),
    db: Session = Depends(get_db),
):
    pools = pool_service.get_pool_list(db, pool_type, status, search)
    return [pool_service.get_pool_with_tn(db, p) for p in pools]


@router.get("/stats")
def pool_stats(db: Session = Depends(get_db)):
    return pool_service.get_pool_stats(db)


@router.get("/{pool_id}", response_model=StockPoolResponse)
def get_pool(pool_id: int, db: Session = Depends(get_db)):
    from app.models.stock_pool import StockPool
    pool = db.query(StockPool).filter(StockPool.id == pool_id).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Pool record not found")
    return pool_service.get_pool_with_tn(db, pool)


@router.post("", response_model=StockPoolResponse)
def create_pool(data: StockPoolCreate, db: Session = Depends(get_db)):
    pool = pool_service.create_pool(db, data)
    # 新增后异步回填历史价格（不阻塞创建；失败可在设置页手动同步重试）
    threading.Thread(target=_async_backfill, args=(pool.stock_code,), daemon=True).start()
    return pool_service.get_pool_with_tn(db, pool)


@router.put("/{pool_id}", response_model=StockPoolResponse)
def update_pool(pool_id: int, data: StockPoolUpdate, db: Session = Depends(get_db)):
    pool = pool_service.update_pool(db, pool_id, data)
    if not pool:
        raise HTTPException(status_code=404, detail="Pool record not found")
    return pool_service.get_pool_with_tn(db, pool)


@router.delete("/{pool_id}")
def delete_pool(pool_id: int, db: Session = Depends(get_db)):
    if not pool_service.delete_pool(db, pool_id):
        raise HTTPException(status_code=404, detail="Pool record not found")
    return {"ok": True}


@router.post("/{pool_id}/close", response_model=StockPoolResponse)
def close_pool(pool_id: int, db: Session = Depends(get_db)):
    pool = pool_service.close_pool(db, pool_id)
    if not pool:
        raise HTTPException(status_code=404, detail="Pool record not found")
    return pool_service.get_pool_with_tn(db, pool)
