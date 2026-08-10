from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.review_note import ReviewNoteCreate, ReviewNoteUpdate, ReviewNoteResponse
from app.services import review_note as review_service

router = APIRouter()


@router.get("", response_model=list[ReviewNoteResponse])
def list_notes(
    ref_type: str = Query(None),
    tag: str = Query(None),
    search: str = Query(None),
    db: Session = Depends(get_db),
):
    return review_service.get_review_list(db, ref_type, tag, search)


@router.get("/tags")
def get_tags(db: Session = Depends(get_db)):
    return review_service.get_all_tags(db)


@router.get("/{note_id}", response_model=ReviewNoteResponse)
def get_note(note_id: int, db: Session = Depends(get_db)):
    from app.models.review_note import ReviewNote
    note = db.query(ReviewNote).filter(ReviewNote.id == note_id).first()
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    return note


@router.post("", response_model=ReviewNoteResponse)
def create_note(data: ReviewNoteCreate, db: Session = Depends(get_db)):
    return review_service.create_review(db, data)


@router.put("/{note_id}", response_model=ReviewNoteResponse)
def update_note(note_id: int, data: ReviewNoteUpdate, db: Session = Depends(get_db)):
    result = review_service.update_review(db, note_id, data)
    if not result:
        raise HTTPException(status_code=404, detail="Note not found")
    return result


@router.delete("/{note_id}")
def delete_note(note_id: int, db: Session = Depends(get_db)):
    if not review_service.delete_review(db, note_id):
        raise HTTPException(status_code=404, detail="Note not found")
    return {"ok": True}
