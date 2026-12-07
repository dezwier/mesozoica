#!/usr/bin/env python3
"""App Store product page header and search results art: one Universal asset.

Apple's Universal asset is a 16:9 PNG at 5244 x 2950 without alpha, cropped to 21:9 for the
header and to 3:2 for search results. The focal card sits on the safe area (1402 x 962 at
1921, 660); the cards on either side may be cropped.

    python3 scripts/generate_app_store_header.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "images" / "dinosaurs" / "Original"
OUT = ROOT / "marketing" / "app-store" / "header" / "universal.png"

W, H = 5244, 2950
SAFE_CENTRE = (1921 + 1402 // 2, 660 + 962 // 2)
DARK = (28, 22, 20)
BROWN = (74, 48, 40)
CREAM = (245, 235, 224)

# Centre first, then outwards in pairs (left, right).
DINOSAURS = ["triceratops", "tyrannosaurus", "stegosaurus", "Chasmosaurus", "allosaurus",
             "parasaurolophus", "spinosaurus"]


def card(name: str, height: int) -> Image.Image:
    art = Image.open(ART / f"{name}.png").convert("RGB")
    width = round(art.width * height / art.height)
    art = art.resize((width, height), Image.Resampling.LANCZOS)
    radius = round(height * 0.035)
    border = max(6, round(height * 0.006))
    framed = Image.new("RGBA", (width + 2 * border, height + 2 * border), (0, 0, 0, 0))
    ImageDraw.Draw(framed).rounded_rectangle(
        (0, 0, framed.width - 1, framed.height - 1), radius + border, fill=CREAM + (255,))
    mask = Image.new("L", art.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), radius, fill=255)
    framed.paste(art, (border, border), mask)
    return framed


def shadow(image: Image.Image, blur: int) -> Image.Image:
    pad = blur * 3
    out = Image.new("RGBA", (image.width + 2 * pad, image.height + 2 * pad), (0, 0, 0, 0))
    alpha = image.getchannel("A").point(lambda a: round(a * 0.75))
    out.paste((0, 0, 0, 255), (pad, pad + blur // 2), alpha)
    return out.filter(ImageFilter.GaussianBlur(blur))


def place(canvas: Image.Image, image: Image.Image, centre: tuple[int, int], angle: float) -> None:
    rotated = image.rotate(angle, Image.Resampling.BICUBIC, expand=True)
    drop = shadow(rotated, 60)
    for layer in (drop, rotated):
        canvas.alpha_composite(
            layer, (centre[0] - layer.width // 2, centre[1] - layer.height // 2))


def backdrop() -> Image.Image:
    canvas = Image.new("RGB", (W, H), DARK)
    glow = Image.new("RGB", (W, H), DARK)
    ImageDraw.Draw(glow).ellipse((W * 0.18, -H * 0.25, W * 0.82, H * 1.05), fill=BROWN)
    return Image.blend(canvas, glow.filter(ImageFilter.GaussianBlur(420)), 0.9).convert("RGBA")


def main() -> None:
    canvas = backdrop()
    cx, cy = SAFE_CENTRE
    # Outer cards first so the centre one lies on top: (slot, height, x offset, y offset, angle).
    slots = [(3, 1500, 2250, 330, 0), (2, 1750, 1600, 260, 0), (1, 1950, 930, 230, 0)]
    for index, height, dx, dy, angle in slots:
        left, right = DINOSAURS[2 * index - 1], DINOSAURS[2 * index]
        place(canvas, card(left, height), (cx - dx, cy + dy), angle + 4 * index)
        place(canvas, card(right, height), (cx + dx, cy + dy), -angle - 4 * index)
    place(canvas, card(DINOSAURS[0], 2150), (cx, cy + 250), 0)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(OUT, "PNG", optimize=True)
    print(f"wrote {OUT} {W}x{H}")


if __name__ == "__main__":
    main()
