from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, JSON, func
from app.database import Base
from sqlalchemy.orm import relationship


class Episode(Base):
    __tablename__ = "episodes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    episode_number = Column(Integer, nullable=False)
    title = Column(String(500), nullable=True)
    chapter_ids_json = Column(JSON, default=list)
    storyboard_json = Column(JSON, nullable=True)  # full storyboard data
    duration_seconds = Column(Float, nullable=True)
    video_path = Column(String(500), nullable=True)
    thumbnail_path = Column(String(500), nullable=True)
    status = Column(String(50), default="pending")  # pending, generating, completed, error
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    project = relationship("Project", back_populates="episodes")
    generation_jobs = relationship("GenerationJob", back_populates="episode", cascade="all, delete-orphan")
    critic_results = relationship("CriticResult", back_populates="episode", cascade="all, delete-orphan")
