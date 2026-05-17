from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.sql import func
from database.database import Base


class VideoTask(Base):
    __tablename__ = "video_tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String, unique=True, index=True, nullable=False)

    # "text_to_video" | "face_swap"
    type = Column(String, nullable=False)

    # "pending" | "processing" | "completed" | "failed"
    status = Column(String, nullable=False, default="pending")

    # Text-to-video fields
    original_idea = Column(Text, nullable=True)
    kling_prompt = Column(Text, nullable=True)
    aspect_ratio = Column(String, nullable=True, default="16:9")
    duration = Column(String, nullable=True, default="5")
    mode = Column(String, nullable=True, default="std")

    # Face-swap fields
    source_video_filename = Column(String, nullable=True)
    face_image_filenames = Column(Text, nullable=True)  # JSON array
    consent_given = Column(Boolean, nullable=False, default=False)

    # Result fields
    output_filename = Column(String, nullable=True)
    output_url = Column(String, nullable=True)
    thumbnail_url = Column(String, nullable=True)
    error_message = Column(Text, nullable=True)

    # External API task id (Kling / face-swap provider)
    external_task_id = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
