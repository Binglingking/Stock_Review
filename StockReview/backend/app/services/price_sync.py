from sqlalchemy.orm import Session
from sqlalchemy import distinct
from app.models.price_track import PriceTrack
from app.models.stock_pool import StockPool
from app.models.holding import Holding
from datetime import datetime
import time

# 沪深300指数代码（存入 price_track 用于 K 线对比曲线）
BENCHMARK_CODE = "000300"
_ak_module = None


def _ak():
    global _ak_module
    if _ak_module is None:
        import akshare as ak
        _ak_module = ak
    return _ak_module


def get_all_active_codes(db: Session) -> set[str]:
    pool_codes = set(
        code for (code,) in db.query(distinct(StockPool.stock_code)).filter(StockPool.status == "tracking").all()
    )
    holding_codes = set(code for (code,) in db.query(distinct(Holding.stock_code)).all())
    return pool_codes | holding_codes


def _normalize_symbol(code: str) -> str:
    """转为 akshare 可用的 6 位数字代码。"""
    return code.replace(".", "").zfill(6) if not code.isdigit() else code.zfill(6)


def _fetch_daily(code: str, start_date: str, end_date: str):
    """拉取日线数据，返回 [(trade_date, close_price), ...]。

    东财接口对超长区间会断开连接，因此按 ≤100 天分段拉取后合并去重。
    """
    from datetime import datetime, timedelta

    def _to_dt(s: str) -> datetime:
        return datetime.strptime(s, "%Y%m%d")

    start = _to_dt(start_date)
    end = _to_dt(end_date)
    rows = []
    seen = set()
    cursor = start
    while cursor <= end:
        seg_start = cursor.strftime("%Y%m%d")
        seg_end = min(cursor + timedelta(days=99), end).strftime("%Y%m%d")
        # 每段最多重试 3 次（东财接口偶发断开连接/限流）
        for attempt in range(3):
            try:
                df = _ak().stock_zh_a_hist(
                    symbol=_normalize_symbol(code), period="daily",
                    start_date=seg_start, end_date=seg_end, adjust="qfq",
                )
                if df is not None and not df.empty:
                    for _, row in df.iterrows():
                        date = str(row["日期"])[:10]
                        if date not in seen:
                            seen.add(date)
                            rows.append((date, float(row["收盘"])))
                break
            except Exception:
                if attempt == 2:
                    # 最后一次失败，静默跳过该段
                    pass
                else:
                    time.sleep(2)
        cursor += timedelta(days=100)

    rows.sort(key=lambda x: x[0])
    return rows


def _fetch_benchmark(start_date: str, end_date: str):
    """拉取沪深300指数日线（用于 K 线对比曲线）。失败静默返回空。"""
    try:
        df = _ak().stock_zh_index_daily(symbol="sh000300")
    except Exception:
        return []
    if df is None or df.empty:
        return []
    rows = []
    for _, row in df.iterrows():
        date = str(row["date"])[:10].replace("/", "-")
        if start_date.replace("-", "") <= date.replace("-", "") <= end_date.replace("-", ""):
            rows.append((date, float(row["close"])))
    return rows


def _upsert_prices(db: Session, code: str, rows: list) -> int:
    written = 0
    for trade_date, close_price in rows:
        existing = (
            db.query(PriceTrack)
            .filter(PriceTrack.stock_code == code, PriceTrack.trade_date == trade_date)
            .first()
        )
        if existing:
            existing.close_price = close_price
        else:
            db.add(PriceTrack(stock_code=code, trade_date=trade_date, close_price=close_price))
        written += 1
    return written


def sync_stock_prices(db: Session, stock_codes: list[str] = None, start_date: str = None, end_date: str = None, with_benchmark: bool = True) -> dict:
    if stock_codes is None:
        stock_codes = list(get_all_active_codes(db))

    if end_date is None:
        end_date = datetime.now().strftime("%Y%m%d")

    synced = 0
    errors = []
    for code in stock_codes:
        try:
            if start_date is None:
                last = (
                    db.query(PriceTrack)
                    .filter(PriceTrack.stock_code == code)
                    .order_by(PriceTrack.trade_date.desc())
                    .first()
                )
                s_date = last.trade_date.replace("-", "") if last else "20240101"
            else:
                s_date = start_date.replace("-", "")

            rows = _fetch_daily(code, s_date, end_date)
            if not rows:
                continue
            _upsert_prices(db, code, rows)
            synced += 1
        except Exception as e:
            errors.append(f"{code}: {str(e)}")

    # 同步沪深300指数（用于清仓复盘/K线的对比曲线）
    if with_benchmark:
        try:
            last = (
                db.query(PriceTrack)
                .filter(PriceTrack.stock_code == BENCHMARK_CODE)
                .order_by(PriceTrack.trade_date.desc())
                .first()
            )
            b_start = last.trade_date.replace("-", "") if last else (start_date or "20240101")
            if isinstance(start_date, str):
                b_start = start_date.replace("-", "")
            benchmark_rows = _fetch_benchmark(b_start, end_date)
            if benchmark_rows:
                _upsert_prices(db, BENCHMARK_CODE, benchmark_rows)
        except Exception as e:
            errors.append(f"{BENCHMARK_CODE}: {str(e)}")

    db.commit()
    return {"synced": synced, "errors": errors}


def backfill_stock(db: Session, stock_code: str, start_date: str = "20240101") -> dict:
    return sync_stock_prices(db, stock_codes=[stock_code], start_date=start_date)


def batch_import(db: Session, pool_records: list[dict] = None, holding_records: list[dict] = None, price_records: list[dict] = None) -> dict:
    result = {
        "pool_imported": 0,
        "pool_errors": [],
        "holding_imported": 0,
        "holding_errors": [],
        "price_imported": 0,
        "price_errors": [],
    }

    if pool_records:
        for i, record in enumerate(pool_records):
            try:
                pool = StockPool(
                    pool_type=record.get("pool_type", "watch"),
                    stock_code=record["stock_code"],
                    stock_name=record["stock_name"],
                    add_date=record["add_date"],
                    add_price=record["add_price"],
                    predict_direction=record.get("predict_direction", "up"),
                    target_price=record.get("target_price"),
                    stop_price=record.get("stop_price"),
                    confidence=record.get("confidence"),
                    tags=record.get("tags"),
                    reason=record.get("reason"),
                    status=record.get("status", "tracking"),
                )
                db.add(pool)
                result["pool_imported"] += 1
            except Exception as e:
                result["pool_errors"].append(f"Row {i}: {str(e)}")

    if holding_records:
        for i, record in enumerate(holding_records):
            try:
                holding = Holding(
                    stock_code=record["stock_code"],
                    stock_name=record["stock_name"],
                    action=record["action"],
                    trade_date=record["trade_date"],
                    price=record["price"],
                    quantity=record["quantity"],
                    fee=record.get("fee", 0),
                    note=record.get("note"),
                )
                db.add(holding)
                result["holding_imported"] += 1
            except Exception as e:
                result["holding_errors"].append(f"Row {i}: {str(e)}")

    if price_records:
        for i, record in enumerate(price_records):
            try:
                stock_code = record["stock_code"]
                trade_date = record["trade_date"]
                close_price = record["close_price"]
                _upsert_prices(db, stock_code, [(trade_date, close_price)])
                result["price_imported"] += 1
            except Exception as e:
                result["price_errors"].append(f"Row {i}: {str(e)}")

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise e

    return result
