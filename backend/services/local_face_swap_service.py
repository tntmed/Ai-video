"""
Local Face Swap — ทำงานบนเครื่อง ไม่ต้องใช้ API key
ใช้ InsightFace + inswapper_128 model

ติดตั้ง:
    pip install insightface onnxruntime opencv-python

โมเดลจะถูก download อัตโนมัติครั้งแรก (~530 MB) ไปที่ ~/.insightface/models/
"""

import os
import time
import uuid
import asyncio
import threading
from pathlib import Path

OUTPUTS_DIR = Path("outputs")

# ── Task store ─────────────────────────────────────────────────────────────
_tasks: dict[str, dict] = {}


def _new_task() -> dict:
    return {"status": "processing", "progress": 0, "output_filename": None,
            "output_url": None, "error": None, "created_at": time.time()}


# ── Core swap logic (runs in a thread) ────────────────────────────────────

def _run_swap(task_id: str, source_video_path: str, face_image_paths: list[str]):
    task = _tasks[task_id]
    try:
        import cv2
        import numpy as np
        import insightface
        from insightface.app import FaceAnalysis
    except ImportError as exc:
        task.update({"status": "failed",
                     "error": f"ขาด dependency: {exc}. รัน: pip install insightface onnxruntime opencv-python"})
        return

    try:
        task["progress"] = 5

        # ── 1. Prepare face analyser ─────────────────────────────────────
        app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
        app.prepare(ctx_id=0, det_size=(640, 640))

        # ── 2. Load face swapper model (auto-download first time) ────────
        swapper = insightface.model_zoo.get_model(
            "inswapper_128.onnx", download=True, download_zip=True
        )

        task["progress"] = 10

        # ── 3. Extract source face(s) from reference images ──────────────
        source_face = None
        for img_path in face_image_paths:
            img = cv2.imread(img_path)
            if img is None:
                continue
            faces = app.get(img)
            if faces:
                source_face = faces[0]
                break   # use the first face found

        if source_face is None:
            raise ValueError("ไม่พบใบหน้าในรูปอ้างอิง กรุณาใช้รูปที่เห็นหน้าชัด")

        task["progress"] = 15

        # ── 4. Open source video ─────────────────────────────────────────
        cap = cv2.VideoCapture(source_video_path)
        if not cap.isOpened():
            raise ValueError("ไม่สามารถเปิดไฟล์วิดีโอได้")

        fps          = cap.get(cv2.CAP_PROP_FPS) or 30
        width        = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height       = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1

        output_filename = f"faceswap_{task_id}.mp4"
        output_path     = OUTPUTS_DIR / output_filename

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out    = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))

        # ── 5. Process frame by frame ────────────────────────────────────
        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            faces_in_frame = app.get(frame)
            result = frame.copy()
            for target_face in faces_in_frame:
                result = swapper.get(result, target_face, source_face, paste_back=True)

            out.write(result)
            frame_idx += 1

            # Progress: 15 → 95 proportional to frames processed
            task["progress"] = 15 + int((frame_idx / total_frames) * 80)

        cap.release()
        out.release()

        # ── 6. Mark complete ─────────────────────────────────────────────
        backend_url = os.getenv("BACKEND_URL", "http://localhost:8000")
        task.update({
            "status":          "completed",
            "progress":        100,
            "output_filename": output_filename,
            "output_url":      f"{backend_url}/outputs/{output_filename}",
        })

    except Exception as exc:
        task.update({"status": "failed", "error": str(exc)})


# ── Public API ─────────────────────────────────────────────────────────────

def is_available() -> bool:
    """Return True if insightface + opencv are importable."""
    try:
        import insightface  # noqa: F401
        import cv2           # noqa: F401
        return True
    except ImportError:
        return False


async def start(source_video_path: str, face_image_paths: list[str]) -> dict:
    task_id = f"local_{uuid.uuid4().hex[:12]}"
    _tasks[task_id] = _new_task()

    # Run in background thread so FastAPI doesn't block
    thread = threading.Thread(
        target=_run_swap,
        args=(task_id, source_video_path, face_image_paths),
        daemon=True,
    )
    thread.start()

    return {"task_id": task_id, "status": "processing"}


async def get_status(task_id: str) -> dict:
    task = _tasks.get(task_id)
    if not task:
        return {"task_id": task_id, "status": "failed", "progress": 0,
                "error": "Task not found"}
    return {
        "task_id":         task_id,
        "status":          task["status"],
        "progress":        task["progress"],
        "output_filename": task.get("output_filename"),
        "output_url":      task.get("output_url"),
        "error":           task.get("error"),
    }
