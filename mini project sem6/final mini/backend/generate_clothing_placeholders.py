"""
generate_clothing_placeholders.py
----------------------------------
Generates simple placeholder clothing PNG images with semi-transparent
alpha channel so the try-on engine has something to overlay.

Each garment is drawn as a stylised flat-lay silhouette using PIL.
Run once from the backend/ directory:

    python generate_clothing_placeholders.py

Files created:
  static/clothing/female/  → female_top_1.png … female_dress_1.png … etc.
  static/clothing/male/    → male_shirt_1.png  … male_bottom_1.png  … etc.
"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import math

# ── Output directories ────────────────────────────────────────────────────
BASE   = Path(__file__).parent
FEMALE = BASE / "static" / "clothing" / "female"
MALE   = BASE / "static" / "clothing" / "male"
FEMALE.mkdir(parents=True, exist_ok=True)
MALE.mkdir(parents=True, exist_ok=True)

# Canvas size for every clothing PNG
W, H = 400, 550


# ══════════════════════════════════════════════════════════════════════════
# Helper: draw a centred label on a transparent canvas
# ══════════════════════════════════════════════════════════════════════════
def _label(draw, text, fill=(255, 255, 255, 200)):
    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except Exception:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((W - tw) // 2, H - 46), text, fill=fill, font=font)


# ══════════════════════════════════════════════════════════════════════════
# Shape builders
# ══════════════════════════════════════════════════════════════════════════

def make_top(color_rgb, name: str) -> Image.Image:
    """T-shirt / blouse silhouette."""
    img  = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r, g, b = color_rgb
    fill  = (r, g, b, 210)
    dark  = (max(r-40, 0), max(g-40, 0), max(b-40, 0), 210)

    # Body rectangle (torso)
    draw.rounded_rectangle([80, 120, 320, 450], radius=20, fill=fill)

    # Left sleeve
    pts = [(80, 120), (10, 170), (30, 230), (80, 210)]
    draw.polygon(pts, fill=fill)

    # Right sleeve
    pts = [(320, 120), (390, 170), (370, 230), (320, 210)]
    draw.polygon(pts, fill=fill)

    # Collar V-neck
    draw.polygon([(160, 120), (200, 175), (240, 120)], fill=dark)

    # Subtle seam lines
    draw.line([(200, 175), (200, 450)], fill=dark, width=2)

    _label(draw, name)
    return img


def make_dress(color_rgb, name: str) -> Image.Image:
    """A-line dress silhouette."""
    img  = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r, g, b = color_rgb
    fill = (r, g, b, 210)
    dark = (max(r-40, 0), max(g-40, 0), max(b-40, 0), 210)

    # Skirt (trapezoid widening towards the bottom)
    draw.polygon([
        (110, 220), (290, 220),   # waist
        (340, 500), (60, 500),    # hem
    ], fill=fill)

    # Bodice
    draw.rounded_rectangle([120, 80, 280, 230], radius=16, fill=fill)

    # Straps
    draw.rectangle([140, 60, 165, 90], fill=fill)
    draw.rectangle([235, 60, 260, 90], fill=fill)

    # Waistband accent
    draw.rectangle([110, 215, 290, 230], fill=dark)

    # Floral-hint dots pattern
    for xi in range(5):
        for yi in range(6):
            cx = 80 + xi * 55 + (yi % 2) * 28
            cy = 270 + yi * 40
            if 60 <= cx <= 340 and 240 <= cy <= 490:
                draw.ellipse([cx-5, cy-5, cx+5, cy+5],
                             fill=(255, 255, 255, 60))

    _label(draw, name)
    return img


def make_bottom(color_rgb, name: str, style="pants") -> Image.Image:
    """Trousers or skirt."""
    img  = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r, g, b = color_rgb
    fill = (r, g, b, 215)
    dark = (max(r-40, 0), max(g-40, 0), max(b-40, 0), 215)

    if style == "skirt":
        # Maxi skirt trapezoid
        draw.polygon([
            (120, 60), (280, 60),
            (340, 490), (60, 490),
        ], fill=fill)
        # Waistband
        draw.rectangle([120, 55, 280, 85], fill=dark)
    else:
        # Left leg
        draw.polygon([
            (120, 60), (200, 60),
            (200, 490), (90, 490),
        ], fill=fill)
        # Right leg
        draw.polygon([
            (200, 60), (280, 60),
            (310, 490), (200, 490),
        ], fill=fill)
        # Waistband
        draw.rectangle([120, 55, 280, 80], fill=dark)
        # Centre seam
        draw.line([(200, 80), (200, 490)], fill=dark, width=2)

    _label(draw, name)
    return img


def make_jacket(color_rgb, name: str) -> Image.Image:
    """Jacket / blazer silhouette."""
    img  = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    r, g, b = color_rgb
    fill  = (r, g, b, 220)
    dark  = (max(r-50, 0), max(g-50, 0), max(b-50, 0), 220)
    lapel = (min(r+20, 255), min(g+20, 255), min(b+20, 255), 220)

    # Body
    draw.rounded_rectangle([75, 100, 325, 470], radius=18, fill=fill)

    # Left sleeve
    draw.polygon([(75, 100), (5, 160), (20, 300), (75, 280)], fill=fill)
    # Right sleeve
    draw.polygon([(325, 100), (395, 160), (380, 300), (325, 280)], fill=fill)

    # Left lapel
    draw.polygon([(200, 100), (200, 240), (130, 150), (150, 100)], fill=lapel)
    # Right lapel
    draw.polygon([(200, 100), (200, 240), (270, 150), (250, 100)], fill=lapel)

    # Button row
    for i in range(3):
        y = 255 + i * 55
        draw.ellipse([190, y, 210, y+20], fill=dark)

    # Pocket (left breast)
    draw.rectangle([105, 200, 160, 240], fill=lapel, outline=dark, width=1)

    _label(draw, name)
    return img


# ══════════════════════════════════════════════════════════════════════════
# FEMALE clothing
# ══════════════════════════════════════════════════════════════════════════
FEMALE_ITEMS = [
    # (filename,            generator,  color,              extra_arg)
    ("female_dress_1.png",  make_dress,  (230, 150, 170),  "Floral Summer Dress"),
    ("female_dress_2.png",  make_dress,  (80,  50, 120),   "Evening Dress"),
    ("female_dress_3.png",  make_dress,  (180, 100, 140),  "Midi Wrap Dress"),
    ("female_top_1.png",    make_top,    (240, 240, 240),  "White Blouse"),
    ("female_top_2.png",    make_top,    (200, 120, 160),  "Crop Top"),
    ("female_top_3.png",    make_top,    (130, 200, 160),  "Floral Blouse"),
    ("female_top_4.png",    make_top,    (180, 180, 220),  "Striped Knit"),
    ("female_bottom_1.png", make_bottom, (60,  90, 150),   "High-Waist Jeans"),
    ("female_bottom_2.png", make_bottom, (200, 160, 210),  "Midi Skirt"),
    ("female_bottom_3.png", make_bottom, (240, 200, 130),  "Flared Skirt"),
]

# ══════════════════════════════════════════════════════════════════════════
# MALE clothing
# ══════════════════════════════════════════════════════════════════════════
MALE_ITEMS = [
    ("male_shirt_1.png",    make_top,     (200, 215, 235),  "Oxford Shirt"),
    ("male_shirt_2.png",    make_top,     (60,  140, 90),   "Polo Shirt"),
    ("male_shirt_3.png",    make_top,     (240, 230, 200),  "Linen Shirt"),
    ("male_shirt_4.png",    make_top,     (50,  50,  50),   "Graphic Tee"),
    ("male_jacket_1.png",   make_jacket,  (30,  30,  30),   "Biker Jacket"),
    ("male_jacket_2.png",   make_jacket,  (70,  100, 150),  "Denim Jacket"),
    ("male_bottom_1.png",   make_bottom,  (180, 160, 130),  "Slim Chinos"),
    ("male_bottom_2.png",   make_bottom,  (50,  70,  120),  "Denim Jeans"),
    ("male_bottom_3.png",   make_bottom,  (90,  110, 80),   "Cargo Pants"),
    ("male_bottom_4.png",   make_bottom,  (60,  60,  80),   "Track Joggers"),
]


# ══════════════════════════════════════════════════════════════════════════
# Run
# ══════════════════════════════════════════════════════════════════════════

def generate_all():
    # Skirt items need the "skirt" style argument
    SKIRT_IDS = {"female_bottom_2.png", "female_bottom_3.png"}

    count = 0
    for fname, fn, color, label in FEMALE_ITEMS:
        kwargs = {"style": "skirt"} if fname in SKIRT_IDS else {}
        img = fn(color, label, **kwargs)
        path = FEMALE / fname
        img.save(str(path))
        print(f"  ✔ {path}")
        count += 1

    for fname, fn, color, label in MALE_ITEMS:
        img = fn(color, label)
        path = MALE / fname
        img.save(str(path))
        print(f"  ✔ {path}")
        count += 1

    print(f"\n✅  {count} placeholder clothing PNGs generated.")
    print("   Replace them with real cutout PNGs at any time — filenames must match.")


if __name__ == "__main__":
    print("Generating placeholder clothing PNGs …\n")
    generate_all()
