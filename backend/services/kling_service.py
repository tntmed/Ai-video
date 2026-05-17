"""
Kling AI text-to-video service.

Docs: https://klingai.com/dev/docs
Auth: JWT token derived from access_key_id + access_key_secret (HS256).
"""

import os
import time
import uuid
import asyncio
import httpx
import jwt  # PyJWT

from services.mock_assets import ensure_mock_sample, mock_output_url

KLING_BASE_URL = os.getenv("KLING_BASE_URL", "https://api.klingai.com")

# Progress mapping from Kling task_status strings
STATUS_PROGRESS = {
    "submitted": 10,
    "processing": 55,
    "succeed": 100,
    "failed": 0,
}


def _is_placeholder(value: str) -> bool:
    """Treat .env template values as unset credentials."""
    if not value or not str(value).strip():
        return True
    v = str(value).strip().lower()
    return v.startswith("your_") or v in ("xxx", "changeme", "placeholder")


def _has_valid_credentials(key_id: str = "", key_secret: str = "") -> bool:
    kid = (key_id or os.getenv("KLING_ACCESS_KEY_ID", "")).strip()
    sec = (key_secret or os.getenv("KLING_ACCESS_KEY_SECRET", "")).strip()
    if _is_placeholder(kid) or _is_placeholder(sec):
        return False
    return bool(kid and sec)


def _generate_jwt(key_id: str = "", key_secret: str = "") -> str:
    access_key_id     = (key_id or os.getenv("KLING_ACCESS_KEY_ID", "")).strip()
    access_key_secret = (key_secret or os.getenv("KLING_ACCESS_KEY_SECRET", "")).strip()

    if not _has_valid_credentials(access_key_id, access_key_secret):
        raise ValueError(
            "Kling credentials missing or still set to placeholders. "
            "Add real keys in Settings (⚙️) or set KLING_ACCESS_KEY_ID / "
            "KLING_ACCESS_KEY_SECRET in backend/.env, or keep MOCK_MODE=true."
        )

    now = int(time.time())
    payload = {
        "iss": access_key_id,
        "exp": now + 1800,
        "nbf": now - 5,
    }
    return jwt.encode(payload, access_key_secret, algorithm="HS256")


def _auth_headers(key_id: str = "", key_secret: str = "") -> dict:
    return {
        "Authorization": f"Bearer {_generate_jwt(key_id, key_secret)}",
        "Content-Type": "application/json",
    }


def _is_mock(kling_key_id: str = "", kling_key_secret: str = "") -> bool:
    """Use mock when MOCK_MODE is on and no real Kling credentials are available."""
    mock_mode = os.getenv("MOCK_MODE", "true").lower() == "true"
    if not mock_mode:
        return False
    return not _has_valid_credentials(kling_key_id, kling_key_secret)


# ── Mock helpers ───────────────────────────────────────────────────────────

_mock_tasks: dict[str, dict] = {}  # in-memory mock store


async def _mock_start_task(prompt: str) -> dict:
    task_id = f"mock_{uuid.uuid4().hex[:12]}"
    mock_url = mock_output_url()
    _mock_tasks[task_id] = {
        "task_id": task_id,
        "task_status": "submitted",
        "created_at": time.time(),
        "mock_video_url": mock_url,
    }
    # Prefetch sample in background so status poll is fast
    try:
        await ensure_mock_sample()
    except Exception as exc:
        print(f"[mock] sample prefetch failed: {exc}")
    return {"task_id": task_id, "task_status": "submitted"}


def _mock_get_status(task_id: str) -> dict:
    task = _mock_tasks.get(task_id)
    if not task:
        return {"task_id": task_id, "task_status": "failed", "error": "not found"}

    elapsed = time.time() - task["created_at"]

    if elapsed < 5:
        task["task_status"] = "submitted"
    elif elapsed < 15:
        task["task_status"] = "processing"
    else:
        task["task_status"] = "succeed"
        task["task_result"] = {
            "videos": [
                {
                    "id": f"video_{uuid.uuid4().hex[:8]}",
                    "url": task.get("mock_video_url") or mock_output_url(),
                    "duration": "5",
                }
            ]
        }

    return task


# ── Public API ─────────────────────────────────────────────────────────────

async def start_text_to_video(
    prompt: str,
    aspect_ratio: str = "16:9",
    duration: str = "5",
    mode: str = "std",
    kling_key_id: str = "",
    kling_key_secret: str = "",
) -> dict:
    if _is_mock(kling_key_id, kling_key_secret):
        await asyncio.sleep(0.3)
        return await _mock_start_task(prompt)

    if not _has_valid_credentials(kling_key_id, kling_key_secret):
        raise ValueError(
            "Kling API keys are required when MOCK_MODE=false. "
            "Set keys in Settings or enable MOCK_MODE=true in backend/.env."
        )

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{KLING_BASE_URL}/v1/videos/text2video",
            headers=_auth_headers(kling_key_id, kling_key_secret),
            json={
                "model_name": "kling-v1",
                "prompt": prompt,
                "negative_prompt": "blur, distortion, watermark, text overlay, ugly, deformed",
                "cfg_scale": 0.5,
                "mode": mode,
                "aspect_ratio": aspect_ratio,
                "duration": duration,
            },
        )
        if response.status_code == 401:
            raise ValueError(
                "Kling rejected the API keys (401 Unauthorized). "
                "Check Access Key ID and Secret in Settings or backend/.env."
            )
        response.raise_for_status()
        data = response.json()

        if data.get("code") != 0:
            raise RuntimeError(f"Kling API error: {data.get('message')}")

        task_data = data["data"]
        return {
            "task_id": task_data["task_id"],
            "task_status": task_data.get("task_status", "submitted"),
        }


async def get_task_status(
    external_task_id: str,
    kling_key_id: str = "",
    kling_key_secret: str = "",
) -> dict:
    """
    Returns a normalized dict:
      task_status: submitted | processing | succeed | failed
      progress:    0-100
      video_url:   str | None
      error:       str | None
    """
    if _is_mock(kling_key_id, kling_key_secret) or external_task_id.startswith("mock_"):
        await asyncio.sleep(0.2)
        raw = _mock_get_status(external_task_id)
    else:
        if not _has_valid_credentials(kling_key_id, kling_key_secret):
            raise ValueError("Kling API keys are required to poll task status.")

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{KLING_BASE_URL}/v1/videos/text2video/{external_task_id}",
                headers=_auth_headers(kling_key_id, kling_key_secret),
            )
            if response.status_code == 401:
                raise ValueError("Kling rejected the API keys (401 Unauthorized).")
            response.raise_for_status()
            data = response.json()

            if data.get("code") != 0:
                raise RuntimeError(f"Kling status error: {data.get('message')}")

            raw = data["data"]

    status = raw.get("task_status", "processing")
    progress = STATUS_PROGRESS.get(status, 50)

    video_url = None
    if status == "succeed":
        videos = raw.get("task_result", {}).get("videos", [])
        if videos:
            video_url = videos[0].get("url")

    return {
        "task_status": status,
        "progress": progress,
        "video_url": video_url,
        "error": raw.get("error"),
    }
