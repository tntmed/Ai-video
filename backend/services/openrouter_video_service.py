"""
OpenRouter Video Generation Service
====================================
Docs: https://openrouter.ai/docs/guides/overview/multimodal/video-generation

Endpoints (current API):
  POST https://openrouter.ai/api/v1/videos
  GET  https://openrouter.ai/api/v1/videos/{jobId}
  GET  https://openrouter.ai/api/v1/videos/models
"""

import os
import uuid
import asyncio
import httpx
from pathlib import Path
from typing import Optional

from services.mock_assets import (
    MOCK_SAMPLE_FILENAME,
    ensure_mock_sample,
    mock_output_url,
)

OPENROUTER_BASE = "https://openrouter.ai/api/v1"
VIDEOS_URL      = f"{OPENROUTER_BASE}/videos"
MODELS_URL      = f"{OPENROUTER_BASE}/videos/models"
OUTPUTS_DIR     = Path("outputs")

DEFAULT_MODEL = os.getenv("DEFAULT_VIDEO_MODEL", "google/veo-3.1")

# job_id -> { polling_url, ... }
_job_meta: dict[str, dict] = {}

# ── Mock store ─────────────────────────────────────────────────────────────
import time as _time
_mock_jobs: dict[str, dict] = {}

FALLBACK_MODELS = [
    {"id": "google/veo-3.1", "label": "Google Veo 3.1"},
    {"id": "google/veo-3", "label": "Google Veo 3"},
    {"id": "alibaba/wan-2.7", "label": "Alibaba Wan 2.7"},
]


def _mock_start(prompt: str, model: str) -> dict:
    gen_id = f"or_mock_{uuid.uuid4().hex[:12]}"
    _mock_jobs[gen_id] = {
        "id":         gen_id,
        "status":     "processing",
        "created_at": _time.time(),
        "prompt":     prompt,
        "model":      model,
    }
    return {"generation_id": gen_id, "status": "processing"}


async def _mock_status(gen_id: str) -> dict:
    job = _mock_jobs.get(gen_id)
    if not job:
        return {
            "generation_id": gen_id,
            "status": "failed",
            "error": "Generation not found",
            "progress": 0,
        }

    elapsed = _time.time() - job["created_at"]
    if elapsed < 15:
        progress = min(int((elapsed / 15) * 90), 90)
        return {
            "generation_id": gen_id,
            "status": "processing",
            "progress": progress,
            "video_url": None,
        }

    try:
        await ensure_mock_sample()
    except Exception as exc:
        print(f"[OR-Video] mock sample ensure failed: {exc}")

    return {
        "generation_id": gen_id,
        "status": "completed",
        "progress": 100,
        "video_url": mock_output_url(),
    }


# ── Helpers ────────────────────────────────────────────────────────────────

def _resolve_key(override: Optional[str]) -> str:
    if override and not override.startswith("your_") and len(override) > 10:
        return override.strip()
    return os.getenv("OPENROUTER_API_KEY", "")


def _auth_headers(api_key: str) -> dict:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:5173",
        "X-Title": "AI Video Generator",
    }


def _is_mock(api_key: str) -> bool:
    mock_mode = os.getenv("MOCK_MODE", "true").lower() == "true"
    has_key = bool(api_key and not api_key.startswith("your_") and len(api_key) > 10)
    return mock_mode and not has_key


def _normalize_status(api_status: str) -> str:
    """Map OpenRouter statuses to frontend: pending|processing|completed|failed."""
    s = (api_status or "pending").lower()
    if s in ("completed", "succeed", "succeeded"):
        return "completed"
    if s in ("failed", "cancelled", "canceled", "expired"):
        return "failed"
    if s in ("in_progress", "processing", "running"):
        return "processing"
    return "processing"  # pending, queued, etc.


def _progress_for_status(api_status: str, normalized: str) -> int:
    s = (api_status or "").lower()
    if normalized == "completed":
        return 100
    if normalized == "failed":
        return 0
    if s in ("in_progress", "processing", "running"):
        return 55
    if s == "pending":
        return 15
    return 40


def _allowed_durations(model: str) -> tuple[int, ...]:
    m = model.lower()
    if "veo" in m:
        return (4, 6, 8)
    if "wan" in m or "kling" in m:
        return (5, 10)
    return (5, 8, 10)


def _snap_duration(duration: int, model: str) -> int:
    allowed = _allowed_durations(model)
    if duration in allowed:
        return duration
    return min(allowed, key=lambda x: abs(x - duration))


def _normalize_aspect_ratio(aspect_ratio: str, model: str) -> str:
    """Veo models only support 16:9 and 9:16."""
    m = model.lower()
    if "veo" in m and aspect_ratio not in ("16:9", "9:16"):
        return "16:9"
    return aspect_ratio


def _build_payload(
    model: str,
    prompt: str,
    duration: int,
    aspect_ratio: str,
) -> dict:
    duration = _snap_duration(duration, model)
    aspect_ratio = _normalize_aspect_ratio(aspect_ratio, model)

    payload: dict = {
        "model": model,
        "prompt": prompt,
        "duration": duration,
        "aspect_ratio": aspect_ratio,
    }

    # Google Veo examples on OpenRouter include resolution
    if "veo" in model.lower():
        payload["resolution"] = os.getenv("OPENROUTER_VIDEO_RESOLUTION", "720p")

    return payload


def _extract_error(data: dict) -> Optional[str]:
    err = data.get("error")
    if isinstance(err, dict):
        return err.get("message") or str(err)
    if isinstance(err, str):
        return err
    return None


async def _parse_error_response(r: httpx.Response) -> str:
    try:
        body = r.json()
        msg = body.get("error", {})
        if isinstance(msg, dict):
            return msg.get("message") or str(msg)
        if isinstance(msg, str):
            return msg
    except Exception:
        pass
    return r.text[:500] if r.text else f"HTTP {r.status_code}"


async def fetch_available_models(api_key_override: Optional[str] = None) -> list[dict]:
    """List video models from OpenRouter (or fallback list)."""
    api_key = _resolve_key(api_key_override)
    if not api_key or _is_mock(api_key):
        return FALLBACK_MODELS

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.get(MODELS_URL, headers=_auth_headers(api_key))
            r.raise_for_status()
            data = r.json()
        models = []
        for m in data.get("data", []):
            mid = m.get("id")
            if mid:
                models.append({
                    "id": mid,
                    "label": m.get("name") or mid,
                })
        return models if models else FALLBACK_MODELS
    except Exception as exc:
        print(f"[OR-Video] models list failed: {exc}")
        return FALLBACK_MODELS


# Backward-compatible static list for imports
AVAILABLE_MODELS = FALLBACK_MODELS


# ── Public API ─────────────────────────────────────────────────────────────

async def start_generation(
    prompt: str,
    model: str = DEFAULT_MODEL,
    duration: int = 5,
    aspect_ratio: str = "9:16",
    api_key_override: Optional[str] = None,
) -> dict:
    api_key = _resolve_key(api_key_override)

    if _is_mock(api_key):
        print("[OR-Video] MOCK start (no valid OpenRouter key on request)")
        await asyncio.sleep(0.3)
        return _mock_start(prompt, model)

    print(f"[OR-Video] REAL API POST {VIDEOS_URL} model={model}")

    if not api_key:
        raise ValueError(
            "OpenRouter API key ไม่ได้ตั้งค่า\n"
            "กด ⚙️ Settings แล้วใส่ OpenRouter API Key "
            "หรือตั้ง OPENROUTER_API_KEY ใน .env"
        )

    payload = _build_payload(model, prompt, duration, aspect_ratio)
    print(f"[OR-Video] payload: model={model} duration={payload['duration']} aspect={payload['aspect_ratio']}")

    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            VIDEOS_URL,
            headers=_auth_headers(api_key),
            json=payload,
        )

    if r.status_code == 401:
        raise ValueError("OpenRouter API key ไม่ถูกต้อง หรือหมดอายุ")
    if r.status_code == 402:
        raise ValueError("OpenRouter เครดิตไม่พอ กรุณาเติมเงิน")
    if r.status_code in (400, 422):
        detail = await _parse_error_response(r)
        print(f"[OR-Video] {r.status_code} error: {detail}")
        allowed = _allowed_durations(model)
        raise ValueError(
            f"OpenRouter ปฏิเสธคำขอ: {detail}\n"
            f"โมเดล {model} ลองใช้ duration {', '.join(map(str, allowed))} วินาที"
        )
    if r.status_code == 404:
        detail = await _parse_error_response(r)
        raise ValueError(
            f"โมเดลหรือ endpoint ไม่พบ (404): {detail}\n"
            f"ลองเปลี่ยน Model ใน dropdown (เช่น google/veo-3.1)"
        )
    if r.status_code not in (200, 201, 202):
        detail = await _parse_error_response(r)
        raise RuntimeError(f"OpenRouter error ({r.status_code}): {detail}")

    data = r.json()
    gen_id = data.get("id") or data.get("generation_id")
    if not gen_id:
        raise RuntimeError(f"OpenRouter ไม่ส่ง job id กลับมา: {data}")

    polling_url = data.get("polling_url") or f"{VIDEOS_URL}/{gen_id}"
    _job_meta[gen_id] = {"polling_url": polling_url}

    return {
        "generation_id": gen_id,
        "status": _normalize_status(data.get("status", "pending")),
    }


async def get_status(
    generation_id: str,
    api_key_override: Optional[str] = None,
) -> dict:
    api_key = _resolve_key(api_key_override)

    if generation_id.startswith("or_mock_") or _is_mock(api_key):
        await asyncio.sleep(0.2)
        return await _mock_status(generation_id)

    meta = _job_meta.get(generation_id, {})
    poll_url = meta.get("polling_url", f"{VIDEOS_URL}/{generation_id}")

    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(poll_url, headers=_auth_headers(api_key))

    if r.status_code == 401:
        raise ValueError("OpenRouter API key ไม่ถูกต้อง")
    if r.status_code >= 400:
        detail = await _parse_error_response(r)
        raise RuntimeError(f"OpenRouter poll error ({r.status_code}): {detail}")

    data = r.json()
    api_status = data.get("status", "pending")
    status = _normalize_status(api_status)
    progress = _progress_for_status(api_status, status)

    video_url = None
    if status == "completed":
        urls = data.get("unsigned_urls") or []
        if urls:
            video_url = urls[0]
        elif generation_id:
            video_url = f"{VIDEOS_URL}/{generation_id}/content?index=0"

    return {
        "generation_id": generation_id,
        "status": status,
        "progress": progress,
        "video_url": video_url,
        "error": _extract_error(data),
    }


async def download_video(
    url: str,
    generation_id: str,
    api_key_override: Optional[str] = None,
) -> Optional[str]:
    """Download completed video to outputs/ and return filename."""
    if url and "/outputs/_mock_sample.mp4" in url:
        try:
            return await ensure_mock_sample()
        except Exception as exc:
            print(f"[OR-Video] mock sample ensure failed: {exc}")
            if (OUTPUTS_DIR / MOCK_SAMPLE_FILENAME).exists():
                return MOCK_SAMPLE_FILENAME
            return None

    api_key = _resolve_key(api_key_override)
    filename = f"or_video_{generation_id[:16]}.mp4"
    dest = OUTPUTS_DIR / filename
    if dest.exists() and dest.stat().st_size > 10_000:
        return filename

    headers = _auth_headers(api_key) if api_key else {}
    try:
        async with httpx.AsyncClient(timeout=180.0, follow_redirects=True) as client:
            async with client.stream("GET", url, headers=headers) as r:
                r.raise_for_status()
                with open(dest, "wb") as f:
                    async for chunk in r.aiter_bytes(8192):
                        f.write(chunk)
        return filename
    except Exception as exc:
        print(f"[OR-Video] download failed: {exc}")
        return None
