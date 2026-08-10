from sqlalchemy import Column, Integer, String, Text
from app.database import Base


class Strategy(Base):
    """策略表：策略是数据不是代码，支持预设模板与用户自定义，可增删改查、归档、版本迭代。"""

    __tablename__ = "strategy"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False)              # 策略名（如 涨停隔夜 v1）
    system = Column(String(10), nullable=False, index=True)  # mainline / tactical / custom
    category = Column(String(20), nullable=False, index=True)  # buy / sell / environment / risk / review
    template_key = Column(String(10), index=True)          # 预设模板标识 T1-T7/S0-S4，自定义为 NULL
    version = Column(Integer, default=1)                   # 版本号，迭代 +1
    source = Column(String(10), default="custom")          # preset(预设) / custom(用户自定义)
    status = Column(String(10), default="draft", index=True)  # draft/active/paused/archived/deleted
    description = Column(Text)                             # 策略说明
    conditions = Column(Text)                              # 条件集 JSON
    risk = Column(Text)                                    # 风控 JSON
    schedule = Column(String(30), default="manual")        # 触发时机 manual/daily_morning/daily_close/14:00/9:15
    superseded_by = Column(Integer)                        # 被新版本替代（版本链）
    enabled_from = Column(String(10))                      # 启用日期 YYYY-MM-DD
    archived_at = Column(String(30))
    created_at = Column(String(30))
