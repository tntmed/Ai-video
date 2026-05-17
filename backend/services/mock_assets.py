"""
Shared mock-mode sample video.

The old Big Buck Bunny GCS URL no longer allows anonymous access.
We keep a copy in outputs/ and serve it via /outputs/_mock_sample.mp4.
"""

import os
import httpx
from pathlib import Path

OUTPUTS_DIR = Path("outputs")
MOCK_SAMPLE_FILENAME = "_mock_sample.mp4"

# Small public-domain sample (~1.5 MB, 5 seconds)
MOCK_SAMPLE_REMOTE_URL = os.getenv(
    "MOCK_SAMPLE_URL",
    "https://download.samplelib.com/mp4/sample-5s.mp4",
)


def mock_output_url() -> str:
    backend_url = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
    return f"{backend_url}/outputs/{MOCK_SAMPLE_FILENAME}"


async def ensure_mock_sample() -> str:
    """Download sample once into outputs/; return filename."""
    OUTPUTS_DIR.mkdir(exist_ok=True)
    dest = OUTPUTS_DIR / MOCK_SAMPLE_FILENAME

    if dest.exists() and dest.stat().st_size > 10_000:
        return MOCK_SAMPLE_FILENAME

    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        async with client.stream("GET", MOCK_SAMPLE_REMOTE_URL) as response:
            response.raise_for_status()
            with open(dest, "wb") as f:
                async for chunk in response.aiter_bytes(8192):
                    f.write(chunk)

    return MOCK_SAMPLE_FILENAME
