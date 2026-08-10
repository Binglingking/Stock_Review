from sqlalchemy import Column, Integer, String, Float, Text, func
from app.database import Base

class StockPool(Base):
    __tablename__ = "stock_pool"

    id = Column(Integer, primary_key=True, autoincrement=True)
    pool_type = Column(String(10), nullable=False, index=True)
    stock_code = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(20), nullable=False)
    add_date = Column(String(10), nullable=False)
    add_price = Column(Float, nullable=False)
    predict_direction = Column(String(10), nullable=False)
    target_price = Column(Float)
    stop_price = Column(Float)
    confidence = Column(Integer)
    tags = Column(String(200))
    reason = Column(Text)
    status = Column(String(10), default="tracking")
    strategy_id = Column(Integer)  # 关联策略表（可选，用于策略验证归因）
    created_at = Column(String(30), server_default=func.now())
