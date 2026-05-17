import os
import httpx
from typing import Optional

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT = """You are a professional AI video prompt engineer specializing in creating
cinematic prompts for Kling AI. When given a user's idea, transform it into a detailed,
vivid, cinematic prompt optimized for Kling's text-to-video model.

Your prompts must:
- Be 50-150 words
- Include camera movement (pan, zoom, dolly, tracking shot, etc.)
- Specify lighting style (golden hour, neon, cinematic, etc.)
- Describe the mood and atmosphere
- Include visual style (hyperrealistic, cinematic, 8K, etc.)
- If a style reference description is provided, reflect that style closely
- Avoid any harmful, violent, sexual, or offensive content
- Avoid faces of real people by name

Return ONLY the prompt text, no explanations."""

STYLE_ANALYSIS_PROMPT = (
    "Describe the visual style, cinematography, lighting, color palette, camera movement, "
    "and mood of this video frame in 2-3 concise sentences. "
    "Focus only on elements that can be replicated in a new AI-generated video."
)

FALLBACK_TEMPLATE = (
    "Cinematic {idea}, dramatic lighting, 8K ultra-detailed, "
    "smooth camera movement, professional cinematography, "
    "hyperrealistic textures, atmospheric depth of field, "
    "golden ratio composition, award-winning visual storytelling."
)


def _resolve_key(key_override: Optional[str]) -> str:
    """Return the override key if valid, otherwise fall back to env."""
    if key_override and key_override.strip() and not key_override.startswith("your_"):
        return key_override.strip()
    return os.getenv("OPENROUTER_API_KEY", "")


def _has_valid_key(key_override: Optional[str] = None) -> bool:
    key = _resolve_key(key_override)
    return bool(key and not key.startswith("your_") and len(key) > 10)


async def generate_kling_prompt(
    idea: str,
    style_description: str = "",
    api_key_override: Optional[str] = None,
) -> str:
    if not _has_valid_key(api_key_override):
        return _fallback_prompt(idea, style_description)

    api_key = _resolve_key(api_key_override)

    model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-3-haiku")

    user_content = f"Create a Kling AI video prompt for: {idea}"
    if style_description:
        user_content += f"\n\nStyle reference to incorporate: {style_description}"

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                OPENROUTER_API_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:5173",
                    "X-Title": "AI Video Generator",
                },
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_content},
                    ],
                    "max_tokens": 300,
                    "temperature": 0.8,
                },
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()

    except Exception as exc:
        print(f"[OpenRouter] Error: {exc} – falling back to template")
        return _fallback_prompt(idea, style_description)


async def analyze_frame_style(
    frame_base64: str,
    api_key_override: Optional[str] = None,
) -> str:
    """
    Send a video frame (base64 JPEG) to a vision-capable model and return
    a short style description suitable for injecting into prompt generation.
    """
    if not _has_valid_key(api_key_override):
        return ""

    api_key = _resolve_key(api_key_override)
    model = os.getenv("OPENROUTER_VISION_MODEL", "anthropic/claude-3-haiku")

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                OPENROUTER_API_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:5173",
                    "X-Title": "AI Video Generator",
                },
                json={
                    "model": model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/jpeg;base64,{frame_base64}",
                                    },
                                },
                                {"type": "text", "text": STYLE_ANALYSIS_PROMPT},
                            ],
                        }
                    ],
                    "max_tokens": 150,
                    "temperature": 0.3,
                },
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()

    except Exception as exc:
        print(f"[OpenRouter] Style analysis error: {exc}")
        return ""


def _fallback_prompt(idea: str, style_description: str = "") -> str:
    base = FALLBACK_TEMPLATE.format(idea=idea)
    if style_description:
        base += f" Visual style: {style_description.strip()}"
    return base
