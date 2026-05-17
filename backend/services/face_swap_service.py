"""
Face Swap Service
=================
Priority order:
  1. local  – InsightFace บนเครื่อง (ไม่ต้องใช้ API key, ทำงานจริง)
  2. akool  – Akool cloud API  (ต้องมี AKOOL_CLIENT_ID / SECRET)
  3. mock   – คืนวิดีโอต้นฉบับ (ใช้สำหรับ dev เท่านั้น)

ตั้งค่าผ่าน .env:
  FACE_SWAP_PROVIDER=local   ← แนะนำสำหรับ localhost
  FACE_SWAP_PROVIDER=mock    ← default (ไม่ swap จริง)
  MOCK_MODE=false            ← ปิด mock mode เพื่อใช้งานจริง
"""

import os
import uuid
import time
import asyncio
import shutil
from pathlib import Path

OUTPUTS_DIR = Path("outputs")
UPLOADS_DIR = Path("uploads")

_mock_face_tasks: dict[str, dict] = {}

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".webm"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


# ── Validation ─────────────────────────────────────────────────────────────

def validate_consent(consent_given: bool) -> None:
    if not consent_given:
        raise ValueError(
            "Consent is required. You must confirm that you own or have explicit "
            "permission for all uploaded faces before proceeding."
        )


def validate_video_file(filename: str, size_bytes: int) -> None:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise ValueError(f"Unsupported video format: {ext}")
    max_mb = int(os.getenv("MAX_VIDEO_SIZE_MB", "200"))
    if size_bytes > max_mb * 1024 * 1024:
        raise ValueError(f"Video exceeds {max_mb} MB limit")


def validate_image_file(filename: str, size_bytes: int) -> None:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError(f"Unsupported image format: {ext}")
    max_mb = int(os.getenv("MAX_IMAGE_SIZE_MB", "10"))
    if size_bytes > max_mb * 1024 * 1024:
        raise ValueError(f"Image exceeds {max_mb} MB limit")


def get_active_provider() -> str:
    """Return the provider that will actually be used."""
    mock_mode = os.getenv("MOCK_MODE", "true").lower() == "true"
    provider  = os.getenv("FACE_SWAP_PROVIDER", "mock").lower()

    if mock_mode and provider not in ("local", "akool"):
        return "mock"
    return provider


# ── Mock ───────────────────────────────────────────────────────────────────

def _mock_start(source_video_path: str, face_image_paths: list[str]) -> dict:
    task_id = f"fs_mock_{uuid.uuid4().hex[:12]}"
    _mock_face_tasks[task_id] = {
        "task_id":           task_id,
        "status":            "processing",
        "created_at":        time.time(),
        "source_video_path": source_video_path,
        "face_image_paths":  face_image_paths,
    }
    return {"task_id": task_id, "status": "processing", "provider": "mock"}


def _mock_status(task_id: str) -> dict:
    task = _mock_face_tasks.get(task_id)
    if not task:
        return {"task_id": task_id, "status": "failed", "error": "Task not found"}

    elapsed = time.time() - task["created_at"]
    if elapsed < 8:
        return {"task_id": task_id, "status": "processing",
                "progress": min(int((elapsed / 8) * 90), 90), "provider": "mock"}

    output_filename = f"faceswap_mock_{task_id}.mp4"
    output_path     = OUTPUTS_DIR / output_filename

    if not output_path.exists():
        src = Path(task["source_video_path"])
        if src.exists():
            shutil.copy2(src, output_path)
        else:
            output_path.write_bytes(b"")

    backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
    return {
        "task_id":         task_id,
        "status":          "completed",
        "progress":        100,
        "output_filename": output_filename,
        "output_url":      f"{backend_url}/outputs/{output_filename}",
        "provider":        "mock",   # frontend uses this to show mock banner
    }


# ── Akool stub ─────────────────────────────────────────────────────────────
#
# TODO(face-swap-provider): implement Akool
#
# async def _akool_start(source_video_url, face_image_urls):
#     token = await _akool_token()
#     async with httpx.AsyncClient(timeout=60) as client:
#         r = await client.post(
#             "https://openapi.akool.com/api/open/v3/faceswap/highquality/specifyimage",
#             headers={"Authorization": f"Bearer {token}"},
#             json={"sourceImage": face_image_urls[0],
#                   "targetVideo": source_video_url,
#                   "faceswapType": 3},
#         )
#         r.raise_for_status()
#         data = r.json()
#         if data["code"] != 1000: raise RuntimeError(data["msg"])
#         return {"task_id": data["data"]["_id"], "status": "processing"}
#
# async def _akool_token():
#     async with httpx.AsyncClient() as client:
#         r = await client.post(
#             "https://openapi.akool.com/api/open/v3/getToken",
#             json={"clientId": os.getenv("AKOOL_CLIENT_ID"),
#                   "clientSecret": os.getenv("AKOOL_CLIENT_SECRET")},
#         )
#         r.raise_for_status()
#         return r.json()["data"]["token"]


# ── Public API ─────────────────────────────────────────────────────────────

async def start_face_swap(
    source_video_path: str,
    face_image_paths: list[str],
    consent_given: bool,
) -> dict:
    validate_consent(consent_given)

    provider = get_active_provider()

    if provider == "local":
        from services import local_face_swap_service as lfs
        if not lfs.is_available():
            raise RuntimeError(
                "InsightFace ยังไม่ได้ติดตั้ง\n\n"
                "วิธีที่ 1 — ติดตั้ง C++ Build Tools แล้วรัน:\n"
                "  pip install insightface onnxruntime opencv-python\n\n"
                "วิธีที่ 2 — ใช้ Replicate API (ง่ายกว่า):\n"
                "  ตั้ง FACE_SWAP_PROVIDER=replicate ใน .env\n"
                "  และใส่ REPLICATE_API_KEY จาก replicate.com"
            )
        return await lfs.start(source_video_path, face_image_paths)

    if provider == "replicate":
        from services import replicate_face_swap_service as rfs
        return await rfs.start(source_video_path, face_image_paths)

    # TODO(face-swap-provider): elif provider == "akool": ...

    # Default: mock
    await asyncio.sleep(0.3)
    return _mock_start(source_video_path, face_image_paths)


async def get_face_swap_status(external_task_id: str) -> dict:
    if external_task_id.startswith("local_"):
        from services import local_face_swap_service as lfs
        return await lfs.get_status(external_task_id)

    # Replicate IDs look like UUIDs (no special prefix)
    provider = get_active_provider()
    if provider == "replicate":
        from services import replicate_face_swap_service as rfs
        return await rfs.get_status(external_task_id)

    # TODO(face-swap-provider): route akool task IDs here

    await asyncio.sleep(0.1)
    return _mock_status(external_task_id)
