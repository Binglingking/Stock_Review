from sqlalchemy import Column, Integer, String, Text, func
from app.database import Base


class ScreeningResult(Base):
    """策略筛选结果（候选池）。"""

    __tablename__ = "screening_result"

    id = Column(Integer, primary_key=True, autoincrement=True)
    strategy_id = Column(Integer, nullable=False, index=True)  # 触发策略
    run_date = Column(String(10), nullable=False, index=True)  # 运行日期
    stock_code = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(20), nullable=False)
    price = Column(String(20))          # 现价（字符串兼容停牌 '-')
    change_pct = Column(String(20))
    turnover = Column(String(20))
    amount = Column(String(20))         # 成交额
    mcap = Column(String(20))           # 流通市值
    main_flow = Column(String(20))      # 主力净流入
    matched_rules = Column(String(100)) # 命中的规则标签
    created_at = Column(String(30), server_default=func.now())
