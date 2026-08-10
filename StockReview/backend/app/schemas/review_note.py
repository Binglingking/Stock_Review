from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional
import re

REF_TYPES = ("pool", "holding", "daily")


class ReviewNoteCreate(BaseModel):
    ref_type: str
    ref_id: Optional[int] = None
    note_date: str
    title: str = Field(min_length=1, max_length=100)
    content: Optional[str] = None
    error_tags: Optional[str] = None

    @field_validator("ref_type")
    @classmethod
    def validate_ref_type(cls, v):
        if v not in REF_TYPES:
            raise ValueError(f"ref_type 必须是 {REF_TYPES} 之一")
        return v

    @field_validator("note_date")
    @classmethod
    def validate_date(cls, v):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            raise ValueError("日期格式必须为 YYYY-MM-DD")
        return v


class ReviewNoteUpdate(BaseModel):
    ref_type: Optional[str] = None
    ref_id: Optional[int] = None
    note_date: Optional[str] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=100)
    content: Optional[str] = None
    error_tags: Optional[str] = None

    @field_validator("ref_type")
    @classmethod
    def validate_ref_type(cls, v):
        if v is not None and v not in REF_TYPES:
            raise ValueError(f"ref_type 必须是 {REF_TYPES} 之一")
        return v

    @field_validator("note_date")
    @classmethod
    def validate_date(cls, v):
        if v is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            raise ValueError("日期格式必须为 YYYY-MM-DD")
        return v


class ReviewNoteResponse(BaseModel):
    id: int
    ref_type: str
    ref_id: Optional[int]
    note_date: str
    title: str
    content: Optional[str]
    error_tags: Optional[str]
    created_at: Optional[str]
    ref_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
