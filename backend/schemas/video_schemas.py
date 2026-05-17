from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ── Text-to-video ──────────────────────────────────────────────────────────

class GeneratePromptRequest(BaseModel):
    idea: str = Field(..., min_length=3, max_length=2000)
    style_description: str = Field(default="", max_length=1000)


class GeneratePromptResponse(BaseModel):
    kling_prompt: str


class AnalyzeStyleRequest(BaseModel):
    frame_base64: str = Field(..., min_length=10)


class AnalyzeStyleResponse(BaseModel):
    style_description: str


class StartTextToVideoRequest(BaseModel):
    kling_prompt: str = Field(..., min_length=10)
    original_idea: Optional[str] = None
    aspect_ratio: str = Field(default="16:9", pattern=r"^(16:9|9:16|1:1)$")
    duration: str = Field(default="5", pattern=r"^(5|10)$")
    mode: str = Field(default="std", pattern=r"^(std|pro)$")


class StartTextToVideoResponse(BaseModel):
    task_id: str
    status: str
    message: str


# ── OpenRouter Video ───────────────────────────────────────────────────────

class OpenRouterVideoRequest(BaseModel):
    prompt: str = Field(..., min_length=5, max_length=2000)
    model: str = Field(default="google/veo-3.1")
    duration: int = Field(default=8, ge=4, le=10)
    aspect_ratio: str = Field(default="16:9", pattern=r"^(16:9|9:16|1:1)$")


class OpenRouterVideoStartResponse(BaseModel):
    generation_id: str
    status: str


class OpenRouterVideoStatusResponse(BaseModel):
    generation_id: str
    status: str          # processing | completed | failed
    progress: int = 0
    video_url: Optional[str] = None
    error: Optional[str] = None


class VideoModelInfo(BaseModel):
    id: str
    label: str


# ── Face swap ──────────────────────────────────────────────────────────────

class StartFaceSwapResponse(BaseModel):
    task_id: str
    status: str
    message: str


# ── Shared status ──────────────────────────────────────────────────────────

class TaskStatusResponse(BaseModel):
    task_id: str
    type: str
    status: str
    progress: int = 0          # 0-100
    output_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    error_message: Optional[str] = None
    kling_prompt: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# ── History ────────────────────────────────────────────────────────────────

class HistoryItem(BaseModel):
    id: int
    task_id: str
    type: str
    status: str
    original_idea: Optional[str] = None
    kling_prompt: Optional[str] = None
    output_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class HistoryResponse(BaseModel):
    items: List[HistoryItem]
    total: int
