from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional
import re

ACTIONS = ("buy", "sell")


class HoldingCreate(BaseModel):
    stock_code: str = Field(min_length=6, max_length=6)
    stock_name: str = Field(min_length=1, max_length=20)
    action: str
    trade_date: str
    price: float = Field(gt=0)
    quantity: int = Field(gt=0)
    fee: Optional[float] = Field(default=0, ge=0)
    note: Optional[str] = None

    @field_validator("stock_code")
    @classmethod
    def validate_stock_code(cls, v):
        if not re.fullmatch(r"\d{6}", v):
            raise ValueError("股票代码必须是6位数字")
        if not (v.startswith("60") or v.startswith("00")):
            raise ValueError("仅支持沪深主板股票（60/00 开头），禁创业板/科创板/北交所")
        return v

    @field_validator("action")
    @classmethod
    def validate_action(cls, v):
        if v not in ACTIONS:
            raise ValueError(f"action 必须是 {ACTIONS} 之一")
        return v

    @field_validator("trade_date")
    @classmethod
    def validate_date(cls, v):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            raise ValueError("日期格式必须为 YYYY-MM-DD")
        return v


class HoldingUpdate(BaseModel):
    stock_code: Optional[str] = None
    stock_name: Optional[str] = None
    action: Optional[str] = None
    trade_date: Optional[str] = None
    price: Optional[float] = Field(default=None, gt=0)
    quantity: Optional[int] = Field(default=None, gt=0)
    fee: Optional[float] = Field(default=None, ge=0)
    note: Optional[str] = None

    @field_validator("stock_code")
    @classmethod
    def validate_stock_code(cls, v):
        if v is None:
            return v
        if not re.fullmatch(r"\d{6}", v):
            raise ValueError("股票代码必须是6位数字")
        if not (v.startswith("60") or v.startswith("00")):
            raise ValueError("仅支持沪深主板股票（60/00 开头），禁创业板/科创板/北交所")
        return v

    @field_validator("action")
    @classmethod
    def validate_action(cls, v):
        if v is not None and v not in ACTIONS:
            raise ValueError(f"action 必须是 {ACTIONS} 之一")
        return v

    @field_validator("trade_date")
    @classmethod
    def validate_date(cls, v):
        if v is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            raise ValueError("日期格式必须为 YYYY-MM-DD")
        return v


class HoldingResponse(BaseModel):
    id: int
    stock_code: str
    stock_name: str
    action: str
    trade_date: str
    price: float
    quantity: int
    fee: float
    note: Optional[str]
    created_at: Optional[str]

    model_config = ConfigDict(from_attributes=True)


class CurrentHolding(BaseModel):
    stock_code: str
    stock_name: str
    net_qty: int
    avg_cost: float
    current_price: Optional[float]
    unrealized_pnl: Optional[float]
    unrealized_pnl_pct: Optional[float]
    market_value: Optional[float]
    realized_pnl: float


class ClosedPosition(BaseModel):
    stock_code: str
    stock_name: str
    sell_date: str
    sell_price: float
    avg_cost: float
    realized_pnl: float
    t7_price: Optional[float] = None
    t7_verdict: Optional[str] = None
    t30_price: Optional[float] = None
    t30_verdict: Optional[str] = None


class HoldingSummary(BaseModel):
    total_market_value: float
    total_unrealized_pnl: float
    total_realized_pnl: float
    annualized_return: float
