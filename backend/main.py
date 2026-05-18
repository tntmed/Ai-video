import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from database.database import create_tables
from routers import text_to_video, face_swap, history, auth
from services.mock_assets import ensure_mock_sample

# ── Directory bootstrap ────────────────────────────────────────────────────
Path("uploads").mkdir(exist_ok=True)
Path("outputs").mkdir(exist_ok=True)

# ── App ────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="AI Video Generator API",
    version="1.0.0",
    description=(
        "Dual-mode AI video generator: Text-to-Video (Kling AI) "
        "and Face Swap (pluggable provider)."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://tknsx.cloud:8080",
        "https://tknsx.cloud:8080",
        "http://tknsx.cloud",
        "https://tknsx.cloud",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve generated videos as static files
app.mount("/outputs", StaticFiles(directory="outputs"), name="outputs")

# ── Routers ────────────────────────────────────────────────────────────────
app.include_router(auth.router, prefix="/api/auth")
app.include_router(text_to_video.router, prefix="/api/text-to-video")
app.include_router(face_swap.router, prefix="/api/face-swap")
app.include_router(history.router, prefix="/api/history")


@app.on_event("startup")
async def startup():
    create_tables()
    mode = os.getenv("MOCK_MODE", "true")
    if mode.lower() == "true":
        try:
            await ensure_mock_sample()
            print("  Mock sample video: ready at /outputs/_mock_sample.mp4")
        except Exception as exc:
            print(f"  Mock sample video: prefetch failed ({exc})")
    print(f"\n{'='*50}")
    print("  AI Video Generator API")
    print(f"  MOCK_MODE = {mode}")
    print(f"  Docs: http://localhost:8000/docs")
    print(f"{'='*50}\n")


@app.get("/")
def root():
    return {"status": "ok", "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)
