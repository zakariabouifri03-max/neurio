"""Generate assets/app.ico (multi-size Windows icon) with a rounded navy tile and a download arrow.

Requires Pillow (`pip install pillow`). The generated file is committed, so building the app does
not need Pillow.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SIZES = [16, 24, 32, 48, 64, 128, 256]
MASTER = 1024


def render(size_px: int) -> Image.Image:
    # Draw at master resolution, then downsample for smooth edges.
    s = MASTER
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    # vertical gradient background (navy -> accent blue)
    grad = Image.new("RGBA", (s, s))
    top, bottom = (22, 30, 58), (56, 110, 255)
    px = grad.load()
    for y in range(s):
        t = y / (s - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,)
        for x in range(s):
            px[x, y] = color
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=230, fill=255)
    img.paste(grad, (0, 0), mask)

    draw = ImageDraw.Draw(img)
    white = (255, 255, 255, 255)
    # download arrow: shaft and head
    draw.rounded_rectangle((452, 210, 572, 620), radius=60, fill=white)
    draw.polygon([(250, 500), (774, 500), (512, 780)], fill=white)
    # tray line
    draw.rounded_rectangle((220, 820, 804, 900), radius=40, fill=(160, 200, 255, 255))
    return img.resize((size_px, size_px), Image.LANCZOS)


def main() -> None:
    out = ROOT / "assets" / "app.ico"
    out.parent.mkdir(parents=True, exist_ok=True)
    images = [render(size) for size in SIZES]
    images[-1].save(out, format="ICO", sizes=[(s, s) for s in SIZES], append_images=images[:-1])
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
