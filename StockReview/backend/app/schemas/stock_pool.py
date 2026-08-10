from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional
import re

POOL_TYPES = ("leader", "funnel", "watch")
DIRECTIONS = ("up", "down", "shock")
POOL_STATUS = ("tracking", "closed")


class StockPoolCreate(BaseModel):
    pool_type: str = Field(description="池子类型: leader/funnel/watch")
    stock_code: str = Field(min_length=6, max_length=6, description="6位股票代码")
    stock_name: str = Field(min_length=1, max_length=20)
    add_date: str = Field(description="入选日期 YYYY-MM-DD")
    add_price: float = Field(gt=0, description="入选价格必须大于0")
    predict_direction: str = Field(description="预测方向: up/down/shock")
    target_price: Optional[float] = Field(default=None, gt=0)
    stop_price: Optional[float] = Field(default=None, gt=0)
    confidence: Optional[int] = Field(default=None, ge=1, le=5)
    tags: Optional[str] = None
    reason: Optional[str] = None

    @field_validator("pool_type")
    @classmethod
    def validate_pool_type(cls, v):
        if v not in POOL_TYPES:
            raise ValueError(f"pool_type 必须是 {POOL_TYPES} 之一")
        return v

    @field_validator("stock_code")
    @classmethod
    def validate_stock_code(cls, v):
        if not re.fullmatch(r"\d{6}", v):
            raise ValueError("股票代码必须是6位数字")
        # 仅沪深主板（60/00 开头），禁创业板(30)/科创(68)/北交(8/4)
        if not (v.startswith("60") or v.startswith("00")):
            raise ValueError("仅支持沪深主板股票（60/00 开头），禁创业板/科创板/北交所")
        return v

    @field_validator("predict_direction")
    @classmethod
    def validate_direction(cls, v):
        if v not in DIRECTIONS:
            raise ValueError(f"predict_direction 必须是 {DIRECTIONS} 之一")
        return v

    @field_validator("add_date")
    @classmethod
    def validate_date(cls, v):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            raise ValueError("日期格式必须为 YYYY-MM-DD")
        return v


class StockPoolUpdate(BaseModel):
    pool_type: Optional[str] = None
    stock_code: Optional[str] = None
    stock_name: Optional[str] = None
    add_date: Optional[str] = None
    add_price: Optional[float] = Field(default=None, gt=0)
    predict_direction: Optional[str] = None
    target_price: Optional[float] = Field(default=None, gt=0)
    stop_price: Optional[float] = Field(default=None, gt=0)
    confidence: Optional[int] = Field(default=None, ge=1, le=5)
    tags: Optional[str] = None
    reason: Optional[str] = None
    status: Optional[str] = None

    @field_validator("pool_type")
    @classmethod
    def validate_pool_type(cls, v):
        if v is not None and v not in POOL_TYPES:
            raise ValueError(f"pool_type 必须是 {POOL_TYPES} 之一")
        return v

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

    @field_validator("predict_direction")
    @classmethod
    def validate_direction(cls, v):
        if v is not None and v not in DIRECTIONS:
            raise ValueError(f"predict_direction 必须是 {DIRECTIONS} 之一")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v):
        if v is not None and v not in POOL_STATUS:
            raise ValueError(f"status 必须是 {POOL_STATUS} 之一")
        return v

    @field_validator("add_date")
    @classmethod
    def validate_date(cls, v):
        if v is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            raise ValueError("日期格式必须为 YYYY-MM-DD")
        return v


class StockPoolResponse(BaseModel):
    id: int
    pool_type: str
    stock_code: str
    stock_name: str
    add_date: str
    add_price: float
    predict_direction: str
    target_price: Optional[float]
    stop_price: Optional[float]
    confidence: Optional[int]
    tags: Optional[str]
    reason: Optional[str]
    status: str
    created_at: Optional[str]
    t1_return: Optional[float] = None
    t3_return: Optional[float] = None
    t7_return: Optional[float] = None
    t30_return: Optional[float] = None
    t1_hit: Optional[str] = None
    t3_hit: Optional[str] = None
    t7_hit: Optional[str] = None
    t30_hit: Optional[str] = None
    current_price: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)
