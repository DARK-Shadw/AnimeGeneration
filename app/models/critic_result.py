from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, JSON, func
from app.database import Base
from sqlalchemy.orm import relationship


class CriticResult(Base):
    __tablename__ = "critic_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    episode_id = Column(Integer, ForeignKey("episodes.id"), nullable=False)
    visual_consistency_score = Column(Float, nullable=True)
    pacing_score = Column(Float, nullable=True)
    audio_sync_score = Column(Float, nullable=True)
    overall_score = Column(Float, nullable=True)
    feedback_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    episode = relationship("Episode", back_populates="critic_results")
