import os
import uuid
import httpx
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException

from dependencies.auth import get_current_user
from sqlalchemy.orm import Session

from database.database import get_db
from database.models import VideoTask
from schemas.video_schemas import (
    AnalyzeStyleRequest,
    AnalyzeStyleResponse,
    GeneratePromptRequest,
    GeneratePromptResponse,
    OpenRouterVideoRequest,
    OpenRouterVideoStartResponse,
    OpenRouterVideoStatusResponse,
    StartTextToVideoRequest,
    StartTextToVideoResponse,
    TaskStatusResponse,
    VideoModelInfo,
)
from services import openrouter_service, kling_service, openrouter_video_service
from services.mock_assets import MOCK_SAMPLE_FILENAME

router = APIRouter(tags=["text-to-video"], dependencies=[Depends(get_current_user)])

OUTPUTS_DIR = Path("outputs")


# ── Prompt & style helpers ─────────────────────────────────────────────────

@router.post("/generate-prompt", response_model=GeneratePromptResponse)
async def generate_prompt(
    body: GeneratePromptRequest,
    x_openrouter_key: Optional[str] = Header(None),
):
    prompt = await openrouter_service.generate_kling_prompt(
        body.idea,
        style_description=body.style_description,
        api_key_override=x_openrouter_key,
    )
    return GeneratePromptResponse(kling_prompt=prompt)


@router.post("/analyze-style", response_model=AnalyzeStyleResponse)
async def analyze_style(
    body: AnalyzeStyleRequest,
    x_openrouter_key: Optional[str] = Header(None),
):
    desc = await openrouter_service.analyze_frame_style(
        body.frame_base64,
        api_key_override=x_openrouter_key,
    )
    return AnalyzeStyleResponse(style_description=desc)


# ── OpenRouter Video (ใหม่) ────────────────────────────────────────────────

@router.get("/openrouter/models")
async def list_models(x_openrouter_key: Optional[str] = Header(None)):
    """Return available OpenRouter video models."""
    models = await openrouter_video_service.fetch_available_models(
        api_key_override=x_openrouter_key,
    )
    return {"models": models}


@router.post("/openrouter", response_model=OpenRouterVideoStartResponse)
async def start_openrouter_video(
    body: OpenRouterVideoRequest,
    x_openrouter_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """
    Start video generation via OpenRouter.
    Uses only OPENROUTER_API_KEY — no Kling credentials needed.
    """
    try:
        result = await openrouter_video_service.start_generation(
            prompt=body.prompt,
            model=body.model,
            duration=body.duration,
            aspect_ratio=body.aspect_ratio,
            api_key_override=x_openrouter_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:400] if exc.response else str(exc)
        raise HTTPException(
            status_code=502,
            detail=f"OpenRouter API error ({exc.response.status_code}): {detail}",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    gen_id = result["generation_id"]

    # Persist to DB so it appears in History
    task = VideoTask(
        task_id=str(uuid.uuid4()),
        type="text_to_video",
        status="processing",
        kling_prompt=body.prompt,
        aspect_ratio=body.aspect_ratio,
        duration=str(body.duration),
        external_task_id=gen_id,   # stores generation_id
    )
    db.add(task)
    db.commit()

    return OpenRouterVideoStartResponse(
        generation_id=gen_id,
        status=result["status"],
    )


@router.get("/openrouter/status/{generation_id}",
            response_model=OpenRouterVideoStatusResponse)
async def get_openrouter_status(
    generation_id: str,
    x_openrouter_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Poll OpenRouter video generation status."""
    try:
        info = await openrouter_video_service.get_status(
            generation_id,
            api_key_override=x_openrouter_key,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    # When completed, download video to local outputs/
    if info["status"] == "completed" and info.get("video_url"):
        local_filename = await openrouter_video_service.download_video(
            info["video_url"],
            generation_id,
            api_key_override=x_openrouter_key,
        )
        backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
        if local_filename:
            info["video_url"] = f"{backend_url}/outputs/{local_filename}"

        # Update DB record
        task = (
            db.query(VideoTask)
            .filter(VideoTask.external_task_id == generation_id)
            .first()
        )
        if task:
            task.status     = "completed"
            task.output_url = info["video_url"]
            db.commit()

    elif info["status"] == "failed":
        task = (
            db.query(VideoTask)
            .filter(VideoTask.external_task_id == generation_id)
            .first()
        )
        if task:
            task.status        = "failed"
            task.error_message = info.get("error")
            db.commit()

    return OpenRouterVideoStatusResponse(
        generation_id=generation_id,
        status=info["status"],
        progress=info.get("progress", 50),
        video_url=info.get("video_url"),
        error=info.get("error"),
    )


# ── Kling direct ───────────────────────────────────────────────────────────

@router.post("/start", response_model=StartTextToVideoResponse)
async def start_generation(
    body: StartTextToVideoRequest,
    db: Session = Depends(get_db),
    x_kling_key_id: Optional[str] = Header(None),
    x_kling_key_secret: Optional[str] = Header(None),
):
    try:
        result = await kling_service.start_text_to_video(
            prompt=body.kling_prompt,
            aspect_ratio=body.aspect_ratio,
            duration=body.duration,
            mode=body.mode,
            kling_key_id=x_kling_key_id or "",
            kling_key_secret=x_kling_key_secret or "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Kling API error ({exc.response.status_code}): {exc.response.text[:300]}",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    task_id = str(uuid.uuid4())
    task = VideoTask(
        task_id=task_id,
        type="text_to_video",
        status="processing",
        original_idea=body.original_idea,
        kling_prompt=body.kling_prompt,
        aspect_ratio=body.aspect_ratio,
        duration=body.duration,
        mode=body.mode,
        external_task_id=result["task_id"],
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    return StartTextToVideoResponse(
        task_id=task_id,
        status="processing",
        message="Video generation started.",
    )


@router.get("/status/{task_id}", response_model=TaskStatusResponse)
async def get_status(
    task_id: str,
    db: Session = Depends(get_db),
    x_kling_key_id: Optional[str] = Header(None),
    x_kling_key_secret: Optional[str] = Header(None),
):
    task = db.query(VideoTask).filter(VideoTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status in ("completed", "failed"):
        return _task_to_response(task)

    try:
        info = await kling_service.get_task_status(
            task.external_task_id,
            kling_key_id=x_kling_key_id or "",
            kling_key_secret=x_kling_key_secret or "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Kling API error ({exc.response.status_code}): {exc.response.text[:300]}",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    kling_status = info["task_status"]
    if kling_status == "succeed":
        video_url       = info.get("video_url")
        output_filename = None
        if video_url:
            if MOCK_SAMPLE_FILENAME in video_url:
                output_filename = MOCK_SAMPLE_FILENAME
            else:
                output_filename = await _download_video(video_url, task_id)
        task.status = "completed"
        backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
        task.output_filename = output_filename
        task.output_url = (
            f"{backend_url}/outputs/{output_filename}" if output_filename else video_url
        )
    elif kling_status == "failed":
        task.status = "failed"
        task.error_message = info.get("error") or "Video generation failed"
    else:
        task.status = "processing"

    db.commit()
    db.refresh(task)
    response = _task_to_response(task)
    response.progress = info["progress"]
    return response


# ── Helpers ────────────────────────────────────────────────────────────────

async def _download_video(url: str, task_id: str) -> str | None:
    filename = f"t2v_{task_id}.mp4"
    dest     = OUTPUTS_DIR / filename
    try:
        async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
            async with client.stream("GET", url) as r:
                r.raise_for_status()
                with open(dest, "wb") as f:
                    async for chunk in r.aiter_bytes(8192):
                        f.write(chunk)
        return filename
    except Exception as exc:
        print(f"[download] Failed: {exc}")
        return None


def _task_to_response(task: VideoTask) -> TaskStatusResponse:
    progress_map = {"pending": 0, "processing": 50, "completed": 100, "failed": 0}
    return TaskStatusResponse(
        task_id=task.task_id,
        type=task.type,
        status=task.status,
        progress=progress_map.get(task.status, 0),
        output_url=task.output_url,
        thumbnail_url=task.thumbnail_url,
        error_message=task.error_message,
        kling_prompt=task.kling_prompt,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )
