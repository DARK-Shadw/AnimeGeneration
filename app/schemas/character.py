from pydantic import BaseModel
from datetime import datetime


class CharacterCreate(BaseModel):
    name: str
    aliases_json: list[str] | None = None
    role: str = "supporting"
    gender: str | None = None
    age_category: str | None = None
    visual_prompt: str | None = None
    voice_config_json: dict | None = None


class CharacterUpdate(BaseModel):
    name: str | None = None
    aliases_json: list[str] | None = None
    role: str | None = None
    gender: str | None = None
    age_category: str | None = None
    visual_prompt: str | None = None
    voice_config_json: dict | None = None


class CharacterResponse(BaseModel):
    id: int
    project_id: int
    name: str
    aliases_json: list | None
    role: str
    gender: str | None
    age_category: str | None
    visual_prompt: str | None
    reference_image_path: str | None
    voice_config_json: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}
