from sqlalchemy import Column, Integer, String, Float, UniqueConstraint
from app.database import Base


class PriceTrack(Base):
    __tablename__ = "price_track"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), nullable=False, index=True)
    trade_date = Column(String(10), nullable=False)
    close_price = Column(Float, nullable=False)

    __table_args__ = (UniqueConstraint("stock_code", "trade_date", name="uq_stock_date"),)
