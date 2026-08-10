from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.price_track import PriceTrack
from app.services.price_sync import BENCHMARK_CODE

router = APIRouter()


@router.get("/{stock_code}")
def get_kline(stock_code: str, days: int = Query(250, ge=10, le=2000), db: Session = Depends(get_db)):
    """返回某只股票的收盘价走势（K线弹窗数据）与沪深300对比曲线。

    price_track 仅存收盘价，因此以收盘价折线 + 入选点 + 沪深300对比呈现。
    """
    code = stock_code.replace(".", "").zfill(6)
    prices = (
        db.query(PriceTrack)
        .filter(PriceTrack.stock_code == code)
        .order_by(PriceTrack.trade_date.desc())
        .limit(days)
        .all()
    )
    if not prices:
        raise HTTPException(status_code=404, detail="该股票暂无行情数据，请先在设置页同步行情")

    prices = list(reversed(prices))
    series = [{"date": p.trade_date, "close": p.close_price} for p in prices]

    # 沪深300 同期对比
    start_date = prices[0].trade_date
    benchmark_rows = (
        db.query(PriceTrack)
        .filter(PriceTrack.stock_code == BENCHMARK_CODE, PriceTrack.trade_date >= start_date)
        .order_by(PriceTrack.trade_date.asc())
        .all()
    )
    benchmark = [{"date": p.trade_date, "close": p.close_price} for p in benchmark_rows]

    return {
        "stock_code": code,
        "prices": series,
        "benchmark": benchmark,
    }
