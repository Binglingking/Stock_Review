from sqlalchemy import Column, Integer, String, Float, Text, func
from app.database import Base


class Holding(Base):
    __tablename__ = "holding"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(20), nullable=False)
    action = Column(String(4), nullable=False)
    trade_date = Column(String(10), nullable=False)
    price = Column(Float, nullable=False)
    quantity = Column(Integer, nullable=False)
    fee = Column(Float, default=0)
    note = Column(Text)
    strategy_id = Column(Integer)  # 关联策略表（可选，用于策略盈亏归因）
    created_at = Column(String(30), server_default=func.now())
