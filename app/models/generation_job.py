from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, func
from app.database import Base
from sqlalchemy.orm import relationship


class GenerationJob(Base):
    __tablename__ = "generation_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    episode_id = Column(Integer, ForeignKey("episodes.id"), nullable=True)
    status = Column(String(50), default="queued")  # queued, running, completed, failed, cancelled
    current_stage = Column(String(50), nullable=True)  # ingest, characters, scene_parse, image_gen, tts, animation, assembly, critic
    progress_pct = Column(Float, default=0.0)
    progress_detail = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    project = relationship("Project", back_populates="generation_jobs")
    user = relationship("User", back_populates="generation_jobs")
    episode = relationship("Episode", back_populates="generation_jobs")
