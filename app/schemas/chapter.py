from pydantic import BaseModel
from datetime import datetime


class ChapterCreate(BaseModel):
    chapter_number: int
    title: str | None = None
    source_text: str


class ChapterResponse(BaseModel):
    id: int
    project_id: int
    chapter_number: int
    title: str | None
    word_count: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
