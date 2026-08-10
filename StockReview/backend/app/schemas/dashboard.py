from pydantic import BaseModel
from typing import Optional


class DashboardStats(BaseModel):
    total_assets: float
    today_pnl: float
    cumulative_win_rate: float
    tracking_count: int


class StrategyWinRate(BaseModel):
    pool_type: str
    t1_rate: float
    t3_rate: float
    t7_rate: float
    t30_rate: float


class SectorHeatmapItem(BaseModel):
    sector: str
    avg_return: float
    count: int


class MonthlyTrendItem(BaseModel):
    month: str
    pnl: float


class TopBottomItem(BaseModel):
    stock_code: str
    stock_name: str
    return_rate: float
