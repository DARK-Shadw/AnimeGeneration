from pydantic import BaseModel
from datetime import datetime


class GenerationStart(BaseModel):
    episode_id: int | None = None
    chapter_ids: list[int] | None = None


class GenerationJobResponse(BaseModel):
    id: int
    project_id: int
    episode_id: int | None
    status: str
    current_stage: str | None
    progress_pct: float
    progress_detail: str | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}
