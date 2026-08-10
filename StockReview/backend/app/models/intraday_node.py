from sqlalchemy import Column, Integer, String, Text, func
from app.database import Base


class IntradayNode(Base):
    """盘中节点快照（09:45/10:30/13:30/14:30/14:55）。"""

    __tablename__ = "intraday_node"

    id = Column(Integer, primary_key=True, autoincrement=True)
    node_label = Column(String(10), nullable=False, index=True)  # 09:45 / 10:30 / ...
    capture_time = Column(String(19), nullable=False)            # YYYY-MM-DD HH:MM:SS
    quotes_json = Column(Text)      # 实时行情快照
    strengths_json = Column(Text)   # 强度评分
    alerts_json = Column(Text)      # 风控预警
    created_at = Column(String(30), server_default=func.now())
