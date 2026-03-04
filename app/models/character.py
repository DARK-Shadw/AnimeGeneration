from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON, func
from app.database import Base
from sqlalchemy.orm import relationship


class Character(Base):
    __tablename__ = "characters"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    name = Column(String(200), nullable=False)
    aliases_json = Column(JSON, default=list)  # ["Su Ling'er", "Ling'er"]
    role = Column(String(50), default="supporting")  # protagonist, antagonist, supporting, minor
    gender = Column(String(20), nullable=True)
    age_category = Column(String(20), nullable=True)  # child, teen, young_adult, adult, elder
    visual_prompt = Column(Text, nullable=True)  # 50-80 word prompt-ready description
    reference_image_path = Column(String(500), nullable=True)
    portrait_url = Column(String(500), nullable=True)  # Pollinations media URL for portrait reference
    reference_seed = Column(Integer, nullable=True)  # seed pinning for consistency
    voice_config_json = Column(JSON, nullable=True)  # {voice_name, rate, pitch, style}
    voice_reference_path = Column(String(500), nullable=True)  # path to .safetensors voice state (Pocket TTS)
    voice_source_json = Column(JSON, nullable=True)  # {"source": "animevox", "character": "...", "anime": "..."}
    wiki_data_json = Column(JSON, nullable=True)  # cached fandom wiki data
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    project = relationship("Project", back_populates="characters")
