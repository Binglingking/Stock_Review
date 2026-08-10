from sqlalchemy import Column, Integer, String, Text, func
from app.database import Base


class DailyReport(Base):
    """每日复盘日报。"""

    __tablename__ = "daily_report"

    id = Column(Integer, primary_key=True, autoincrement=True)
    report_date = Column(String(10), nullable=False, unique=True, index=True)
    content_json = Column(Text)  # 结构化日报 JSON（前端渲染）
    content_md = Column(Text)    # Markdown 存档
    created_at = Column(String(30), server_default=func.now())
