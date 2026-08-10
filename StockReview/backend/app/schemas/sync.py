from pydantic import BaseModel
from typing import Optional


class BatchPriceRecord(BaseModel):
    stock_code: str
    trade_date: str
    close_price: float


class BatchImportRequest(BaseModel):
    pool_records: Optional[list[dict]] = None
    holding_records: Optional[list[dict]] = None
    price_records: Optional[list[BatchPriceRecord]] = None


class BatchImportResult(BaseModel):
    pool_imported: int = 0
    pool_errors: list[str] = []
    holding_imported: int = 0
    holding_errors: list[str] = []
    price_imported: int = 0
    price_errors: list[str] = []
