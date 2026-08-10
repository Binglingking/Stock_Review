from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.stock_pool import StockPool
from app.schemas.stock_pool import StockPoolCreate, StockPoolUpdate
from app.utils.helpers import calc_tn_return, judge_hit, get_latest_price


def get_pool_list(db: Session, pool_type: str = None, status: str = None, search: str = None):
    query = db.query(StockPool)
    if pool_type:
        query = query.filter(StockPool.pool_type == pool_type)
    if status:
        query = query.filter(StockPool.status == status)
    if search:
        query = query.filter(
            (StockPool.stock_code.contains(search)) | (StockPool.stock_name.contains(search))
        )
    return query.order_by(StockPool.created_at.desc()).all()


def get_pool_with_tn(db: Session, pool: StockPool) -> dict:
    data = {
        "id": pool.id,
        "pool_type": pool.pool_type,
        "stock_code": pool.stock_code,
        "stock_name": pool.stock_name,
        "add_date": pool.add_date,
        "add_price": pool.add_price,
        "predict_direction": pool.predict_direction,
        "target_price": pool.target_price,
        "stop_price": pool.stop_price,
        "confidence": pool.confidence,
        "tags": pool.tags,
        "reason": pool.reason,
        "status": pool.status,
        "created_at": pool.created_at,
        "current_price": get_latest_price(db, pool.stock_code),
    }
    for n, label in [(1, "t1"), (3, "t3"), (7, "t7"), (30, "t30")]:
        ret = calc_tn_return(db, pool.stock_code, pool.add_date, pool.add_price, n)
        data[f"{label}_return"] = ret
        data[f"{label}_hit"] = judge_hit(pool.predict_direction, ret)
    return data


def create_pool(db: Session, data: StockPoolCreate) -> StockPool:
    pool = StockPool(**data.model_dump())
    db.add(pool)
    db.commit()
    db.refresh(pool)
    return pool


def update_pool(db: Session, pool_id: int, data: StockPoolUpdate) -> StockPool | None:
    pool = db.query(StockPool).filter(StockPool.id == pool_id).first()
    if not pool:
        return None
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(pool, key, value)
    db.commit()
    db.refresh(pool)
    return pool


def delete_pool(db: Session, pool_id: int) -> bool:
    pool = db.query(StockPool).filter(StockPool.id == pool_id).first()
    if not pool:
        return False
    db.delete(pool)
    db.commit()
    return True


def close_pool(db: Session, pool_id: int) -> StockPool | None:
    pool = db.query(StockPool).filter(StockPool.id == pool_id).first()
    if not pool:
        return None
    pool.status = "closed"
    db.commit()
    db.refresh(pool)
    return pool


def get_pool_stats(db: Session) -> list[dict]:
    results = []
    for pool_type in ["leader", "funnel", "watch"]:
        pools = db.query(StockPool).filter(StockPool.pool_type == pool_type).all()
        if not pools:
            continue
        stats = {"pool_type": pool_type, "total": len(pools)}
        for n, label in [(1, "t1"), (3, "t3"), (7, "t7"), (30, "t30")]:
            hit_count = 0
            total_with_data = 0
            for p in pools:
                ret = calc_tn_return(db, p.stock_code, p.add_date, p.add_price, n)
                if ret is not None:
                    total_with_data += 1
                    if judge_hit(p.predict_direction, ret) == "hit":
                        hit_count += 1
            stats[f"{label}_rate"] = round(hit_count / total_with_data * 100, 1) if total_with_data > 0 else 0
        results.append(stats)
    return results
