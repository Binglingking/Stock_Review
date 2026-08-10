from sqlalchemy.orm import Session
from app.models.review_note import ReviewNote
from app.models.stock_pool import StockPool
from app.models.holding import Holding
from app.schemas.review_note import ReviewNoteCreate, ReviewNoteUpdate


def _resolve_ref_name(db: Session, ref_type: str, ref_id: int | None) -> str | None:
    """解析关联对象名称，用于前端展示"关联股票标签"。"""
    if ref_id is None:
        return None
    if ref_type == "pool":
        pool = db.query(StockPool).filter(StockPool.id == ref_id).first()
        return f"{pool.stock_name}({pool.stock_code})" if pool else None
    if ref_type == "holding":
        h = db.query(Holding).filter(Holding.id == ref_id).first()
        return f"{h.stock_name}({h.stock_code})" if h else None
    return None


def get_review_list(db: Session, ref_type: str = None, tag: str = None, search: str = None):
    query = db.query(ReviewNote)
    if ref_type:
        query = query.filter(ReviewNote.ref_type == ref_type)
    if tag:
        query = query.filter(ReviewNote.error_tags.contains(tag))
    if search:
        # 支持按标题、正文内容、错误标签搜索（含股票名/代码）
        query = query.filter(
            (ReviewNote.title.contains(search))
            | (ReviewNote.content.contains(search))
            | (ReviewNote.error_tags.contains(search))
        )
    notes = query.order_by(ReviewNote.note_date.desc(), ReviewNote.id.desc()).all()

    # 附加关联对象名称
    result = []
    for n in notes:
        item = {
            "id": n.id,
            "ref_type": n.ref_type,
            "ref_id": n.ref_id,
            "note_date": n.note_date,
            "title": n.title,
            "content": n.content,
            "error_tags": n.error_tags,
            "created_at": n.created_at,
            "ref_name": _resolve_ref_name(db, n.ref_type, n.ref_id),
        }
        result.append(item)
    return result


def create_review(db: Session, data: ReviewNoteCreate) -> ReviewNote:
    note = ReviewNote(**data.model_dump())
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


def update_review(db: Session, note_id: int, data: ReviewNoteUpdate) -> ReviewNote | None:
    note = db.query(ReviewNote).filter(ReviewNote.id == note_id).first()
    if not note:
        return None
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(note, key, value)
    db.commit()
    db.refresh(note)
    return note


def delete_review(db: Session, note_id: int) -> bool:
    note = db.query(ReviewNote).filter(ReviewNote.id == note_id).first()
    if not note:
        return False
    db.delete(note)
    db.commit()
    return True


def get_all_tags(db: Session) -> list[str]:
    notes = db.query(ReviewNote).filter(ReviewNote.error_tags.isnot(None)).all()
    tags = set()
    for n in notes:
        if n.error_tags:
            for tag in n.error_tags.split(","):
                tag = tag.strip()
                if tag:
                    tags.add(tag)
    return sorted(tags)
