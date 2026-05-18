#!/usr/bin/env python3
"""Generate PNG home-screen icons from brand colors."""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent / "public"
BRAND = (99, 102, 241)
BRAND_DARK = (124, 58, 237)
BG = (10, 10, 21)


def lerp(a: int, b: int, t: float) -> int:
    return int(a + (b - a) * t)


def brand_at(t: float) -> tuple[int, int, int]:
    return (lerp(BRAND[0], BRAND_DARK[0], t), lerp(BRAND[1], BRAND_DARK[1], t), lerp(BRAND[2], BRAND_DARK[2], t))


def draw_icon(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (*BG, 255))
    draw = ImageDraw.Draw(img)
    pad = size // 8
    radius = size // 5

    for y in range(pad, size - pad):
        t = (y - pad) / max(size - 2 * pad - 1, 1)
        color = brand_at(min(t * 1.2, 1.0))
        draw.line([(pad, y), (size - pad, y)], fill=(*color, 255))

    draw.rounded_rectangle([pad, pad, size - pad, size - pad], radius=radius, outline=(255, 255, 255, 40), width=max(2, size // 128))

    # clapper stripes
    top_h = int(size * 0.22)
    stripe_y = pad + top_h
    draw.polygon(
        [(pad, stripe_y), (size - pad, stripe_y), (size - pad - size * 0.08, pad), (pad + size * 0.08, pad)],
        fill=(255, 255, 255, 60),
    )
    sw = int(size * 0.09)
    for i, ox in enumerate([0.18, 0.38, 0.58]):
        x = int(pad + size * ox)
        draw.polygon([(x, pad), (x + sw, pad), (x + sw * 0.6, stripe_y), (x - sw * 0.2, stripe_y)], fill=(255, 255, 255, 220))

    # play triangle
    cx, cy = size // 2, int(size * 0.58)
    r = int(size * 0.14)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 45))
    tri = int(size * 0.11)
    draw.polygon([(cx - tri // 2, cy - tri), (cx - tri // 2, cy + tri), (cx + tri, cy)], fill=(255, 255, 255, 255))

    # spark
    sx, sy = int(size * 0.72), int(size * 0.26)
    s = max(4, size // 32)
    draw.polygon(
        [(sx, sy - s * 2), (sx + s, sy), (sx, sy + s * 2), (sx - s, sy), (sx, sy)],
        fill=(255, 255, 255, 230),
    )
    draw.polygon(
        [(sx - s * 2, sy), (sx, sy - s), (sx + s * 2, sy), (sx, sy + s)],
        fill=(255, 255, 255, 230),
    )

    return img


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    for name, size in [("apple-touch-icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512), ("favicon-32.png", 32)]:
        draw_icon(size).save(ROOT / name, "PNG")
        print(f"  wrote {name} ({size}x{size})")


if __name__ == "__main__":
    main()
