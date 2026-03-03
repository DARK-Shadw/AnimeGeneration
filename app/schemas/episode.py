from pydantic import BaseModel
from datetime import datetime


class EpisodeCreate(BaseModel):
    episode_number: int
    title: str | None = None
    chapter_ids_json: list[int] | None = None


class EpisodeResponse(BaseModel):
    id: int
    project_id: int
    episode_number: int
    title: str | None
    chapter_ids_json: list | None
    duration_seconds: float | None
    video_path: str | None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
