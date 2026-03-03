from pydantic import BaseModel
from datetime import datetime


class ProjectCreate(BaseModel):
    title: str
    novel_url: str | None = None
    cover_image_url: str | None = None
    synopsis: str | None = None
    settings_json: dict | None = None


class ProjectUpdate(BaseModel):
    title: str | None = None
    novel_url: str | None = None
    cover_image_url: str | None = None
    synopsis: str | None = None
    settings_json: dict | None = None
    status: str | None = None


class ProjectResponse(BaseModel):
    id: int
    user_id: int
    title: str
    novel_url: str | None
    cover_image_url: str | None
    synopsis: str | None
    settings_json: dict | None
    status: str
    created_at: datetime
    updated_at: datetime | None

    model_config = {"from_attributes": True}


class ProjectListResponse(BaseModel):
    projects: list[ProjectResponse]
    total: int
