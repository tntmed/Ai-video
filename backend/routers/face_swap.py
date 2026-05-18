import os
import uuid
import json
import aiofiles
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, Header, UploadFile, HTTPException
from sqlalchemy.orm import Session

from dependencies.auth import get_current_user
from database.database import get_db
from database.models import VideoTask
from schemas.video_schemas import StartFaceSwapResponse, TaskStatusResponse
from services import face_swap_service

router = APIRouter(tags=["face-swap"], dependencies=[Depends(get_current_user)])

UPLOADS_DIR = Path("uploads")
OUTPUTS_DIR = Path("outputs")

ALLOWED_VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/avi", "video/webm"}
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


@router.post("/start", response_model=StartFaceSwapResponse)
async def start_face_swap(
    source_video: UploadFile = File(..., description="Source video file"),
    face_images: list[UploadFile] = File(..., description="1-3 face reference photos"),
    consent_given: bool = Form(..., description="Explicit consent checkbox"),
    db: Session = Depends(get_db),
    x_replicate_key: Optional[str] = Header(None),
):
    """
    Start a face-swap job.

    ETHICAL REQUIREMENTS:
    - consent_given must be True.
    - Users must only upload faces they own or have explicit permission to use.
    - This endpoint rejects requests without consent at the service layer.
    """
    # ── Consent gate ───────────────────────────────────────────────────────
    if not consent_given:
        raise HTTPException(
            status_code=400,
            detail="Consent is required before starting a face swap.",
        )

    # ── Validate counts ────────────────────────────────────────────────────
    if not (1 <= len(face_images) <= 3):
        raise HTTPException(
            status_code=400, detail="Please upload between 1 and 3 face reference images."
        )

    # ── Validate & save source video ───────────────────────────────────────
    if source_video.content_type not in ALLOWED_VIDEO_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported video type: {source_video.content_type}",
        )

    video_content = await source_video.read()
    face_swap_service.validate_video_file(source_video.filename or "video.mp4", len(video_content))

    video_ext = Path(source_video.filename or "video.mp4").suffix or ".mp4"
    video_filename = f"src_{uuid.uuid4().hex}{video_ext}"
    video_path = UPLOADS_DIR / video_filename

    async with aiofiles.open(video_path, "wb") as f:
        await f.write(video_content)

    # ── Validate & save face images ────────────────────────────────────────
    face_filenames = []
    for img in face_images:
        if img.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported image type: {img.content_type}",
            )
        img_content = await img.read()
        face_swap_service.validate_image_file(img.filename or "face.jpg", len(img_content))

        img_ext = Path(img.filename or "face.jpg").suffix or ".jpg"
        img_filename = f"face_{uuid.uuid4().hex}{img_ext}"
        img_path = UPLOADS_DIR / img_filename

        async with aiofiles.open(img_path, "wb") as f:
            await f.write(img_content)

        face_filenames.append(str(img_path))

    # ── Start face swap ────────────────────────────────────────────────────
    try:
        # Pass Replicate key override from header if provided
        if x_replicate_key:
            os.environ["REPLICATE_API_KEY"] = x_replicate_key

        result = await face_swap_service.start_face_swap(
            source_video_path=str(video_path),
            face_image_paths=face_filenames,
            consent_given=consent_given,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    task_id = str(uuid.uuid4())
    task = VideoTask(
        task_id=task_id,
        type="face_swap",
        status="processing",
        source_video_filename=video_filename,
        face_image_filenames=json.dumps(face_filenames),
        consent_given=consent_given,
        external_task_id=result["task_id"],
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    return StartFaceSwapResponse(
        task_id=task_id,
        status="processing",
        message="Face swap started. Poll /status/{task_id} for updates.",
    )


@router.get("/status/{task_id}", response_model=TaskStatusResponse)
async def get_status(task_id: str, db: Session = Depends(get_db)):
    task = db.query(VideoTask).filter(VideoTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status in ("completed", "failed"):
        return _task_to_response(task)

    try:
        info = await face_swap_service.get_face_swap_status(task.external_task_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    provider_status = info.get("status", "processing")

    if provider_status == "completed":
        task.status = "completed"
        task.output_filename = info.get("output_filename")
        task.output_url = info.get("output_url")
    elif provider_status == "failed":
        task.status = "failed"
        task.error_message = info.get("error") or "Face swap failed"
    else:
        task.status = "processing"

    db.commit()
    db.refresh(task)

    response = _task_to_response(task)
    response.progress = info.get("progress", 50)
    return response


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
        created_at=task.created_at,
        updated_at=task.updated_at,
    )
