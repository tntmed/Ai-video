"""
Replicate Face Swap Service
============================
ใช้ Replicate API สำหรับ face swap บนคลาวด์
ไม่ต้องติดตั้ง C++ Build Tools ใดๆ

Setup:
  1. สมัครที่ https://replicate.com
  2. คัดลอก API Token จาก https://replicate.com/account/api-tokens
  3. ตั้งใน .env:
       REPLICATE_API_KEY=r8_xxxxxxxxxxxxxxxx
       FACE_SWAP_PROVIDER=replicate

ราคา: ~$0.01-0.05 ต่อวิดีโอ 1 นาที
"""

import os
import asyncio
import uuid
import httpx
import base64
from pathlib import Path

OUTPUTS_DIR = Path("outputs")

# Replicate model for face swap (video-capable)
# https://replicate.com/omniedgeio/face-swap
REPLICATE_MODEL = os.getenv(
    "REPLICATE_FACE_SWAP_MODEL",
    "omniedgeio/face-swap:c2d783366e8d32e6e82c40682fab6b746c5a2e7f5b78eebe2f2f9f61bbd2e9b2",
)

REPLICATE_API_URL = "https://api.replicate.com/v1/predictions"

_tasks: dict[str, dict] = {}


def _file_to_data_uri(path: str) -> str:
    """Read a file and return a base64 data URI."""
    p    = Path(path)
    ext  = p.suffix.lstrip(".").lower()
    mime = {
        "mp4":  "video/mp4",
        "mov":  "video/quicktime",
        "avi":  "video/avi",
        "webm": "video/webm",
        "jpg":  "image/jpeg",
        "jpeg": "image/jpeg",
        "png":  "image/png",
        "webp": "image/webp",
    }.get(ext, "application/octet-stream")

    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return f"data:{mime};base64,{b64}"


async def start(source_video_path: str, face_image_paths: list[str]) -> dict:
    api_key = os.getenv("REPLICATE_API_KEY", "")
    if not api_key or api_key.startswith("r8_xxx"):
        raise ValueError(
            "REPLICATE_API_KEY ยังไม่ได้ตั้ง\n"
            "สมัครที่ replicate.com แล้วใส่ key ใน Settings หรือ .env"
        )

    target_uri = _file_to_data_uri(source_video_path)
    swap_uri   = _file_to_data_uri(face_image_paths[0])

    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            REPLICATE_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Prefer": "respond-async",
            },
            json={
                "version": REPLICATE_MODEL.split(":")[-1] if ":" in REPLICATE_MODEL else REPLICATE_MODEL,
                "input": {
                    "target_image": target_uri,
                    "swap_image":   swap_uri,
                },
            },
        )
        r.raise_for_status()
        data = r.json()

    task_id = data["id"]
    _tasks[task_id] = {
        "replicate_id": task_id,
        "poll_url":     data.get("urls", {}).get("get", f"{REPLICATE_API_URL}/{task_id}"),
        "status":       "processing",
        "progress":     10,
    }
    return {"task_id": task_id, "status": "processing"}


async def get_status(task_id: str) -> dict:
    api_key = os.getenv("REPLICATE_API_KEY", "")
    task    = _tasks.get(task_id, {})
    poll_url = task.get("poll_url", f"{REPLICATE_API_URL}/{task_id}")

    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(
            poll_url,
            headers={"Authorization": f"Bearer {api_key}"},
        )
        r.raise_for_status()
        data = r.json()

    rep_status = data.get("status", "processing")
    # Replicate statuses: starting | processing | succeeded | failed | canceled

    if rep_status == "succeeded":
        output = data.get("output")
        # output may be a URL string or list
        output_url = output[0] if isinstance(output, list) else output

        # Download to local storage
        output_filename = await _download(output_url, task_id)
        backend_url     = os.getenv("BACKEND_URL", "http://localhost:8000")

        return {
            "task_id":         task_id,
            "status":          "completed",
            "progress":        100,
            "output_filename": output_filename,
            "output_url": f"{backend_url}/outputs/{output_filename}" if output_filename else output_url,
            "provider": "replicate",
        }

    if rep_status in ("failed", "canceled"):
        return {
            "task_id":  task_id,
            "status":   "failed",
            "progress": 0,
            "error":    data.get("error") or f"Replicate status: {rep_status}",
        }

    # Estimate progress from logs length
    logs    = data.get("logs") or ""
    progress = min(10 + len(logs) // 20, 90)
    return {"task_id": task_id, "status": "processing", "progress": progress}


async def _download(url: str, task_id: str) -> str | None:
    filename = f"faceswap_replicate_{task_id[:12]}.mp4"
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
        print(f"[Replicate] download failed: {exc}")
        return None
