from sqlalchemy import Column, Integer, String, Text, func
from app.database import Base


class ReviewNote(Base):
    __tablename__ = "review_note"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ref_type = Column(String(10), nullable=False, index=True)
    ref_id = Column(Integer)
    note_date = Column(String(10), nullable=False, index=True)
    title = Column(String(100), nullable=False)
    content = Column(Text)
    error_tags = Column(String(200))
    created_at = Column(String(30), server_default=func.now())
