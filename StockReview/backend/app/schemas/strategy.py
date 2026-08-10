from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, Any

VALID_SYSTEMS = ("mainline", "tactical", "custom")
VALID_CATEGORIES = ("buy", "sell", "environment", "risk", "review")
VALID_STATUS = ("draft", "active", "paused", "archived", "deleted")


class StrategyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    system: str = Field(default="custom")
    category: str = Field(default="buy")
    description: Optional[str] = None
    conditions: Optional[dict] = None
    risk: Optional[dict] = None
    schedule: Optional[str] = Field(default=None, max_length=30)
    from_template_id: Optional[int] = None

    @field_validator("system")
    @classmethod
    def check_system(cls, v):
        if v not in VALID_SYSTEMS:
            raise ValueError(f"system 必须是 {VALID_SYSTEMS} 之一")
        return v

    @field_validator("category")
    @classmethod
    def check_category(cls, v):
        if v not in VALID_CATEGORIES:
            raise ValueError(f"category 必须是 {VALID_CATEGORIES} 之一")
        return v


class StrategyUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    conditions: Optional[dict] = None
    risk: Optional[dict] = None
    schedule: Optional[str] = None


class StrategyStatusChange(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def check_status(cls, v):
        if v not in VALID_STATUS:
            raise ValueError(f"status 必须是 {VALID_STATUS} 之一")
        return v


class StrategyResponse(BaseModel):
    id: int
    name: str
    system: str
    category: str
    template_key: Optional[str]
    version: int
    source: str
    status: str
    description: Optional[str]
    conditions: Optional[Any]
    risk: Optional[Any]
    schedule: str
    superseded_by: Optional[int]
    enabled_from: Optional[str]
    archived_at: Optional[str]
    created_at: Optional[str]

    model_config = ConfigDict(from_attributes=True)


class ValidationResponse(BaseModel):
    strategy_id: int
    pool_tn: dict
    holding_pnl: dict
