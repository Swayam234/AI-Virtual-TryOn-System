"""
skin_tone.py — Skin Tone Detection for Smart Fit
=================================================
Detects the dominant skin tone from a person's photo using:
  1. Face/upper-body region sampling (via MediaPipe face bounding box or
     center-crop fallback)
  2. K-Means clustering on YCbCr skin-masked pixels
  3. Mapping to Monk Skin Tone (MST) scale approximation

Returns:
  - tone_label  : MST-style label ("Fair", "Light", "Medium", "Tan",
                  "Brown", "Dark Brown", "Deep")
  - tone_hex    : dominant skin hex colour
  - palette     : list of 5 complementary / flattering colour hex codes
  - palette_names: matching colour family names

Usage:
    from modules.skin_tone import SkinToneAnalyzer
    analyzer = SkinToneAnalyzer()
    result   = analyzer.analyze(image_bgr_numpy_array)
"""

import cv2
import numpy as np
import logging
from typing import Dict, Any, List

log = logging.getLogger(__name__)


# ── Monk Skin Tone bins (approximate YCbCr Cb range) ──────────────────────
# Ordered light → dark by average luminance of the skin mask
MST_BINS = [
    # (max_avg_Y, label, representative_hex)
    (230, "Fair",       "#fde8d8"),
    (210, "Light",      "#f1c6a0"),
    (195, "Medium",     "#d4956a"),
    (180, "Tan",        "#c17d48"),
    (165, "Brown",      "#9f6239"),
    (145, "Dark Brown", "#7a4629"),
    (  0, "Deep",       "#4a2314"),
]

# Flattering colour palettes per tone (5 hex colours)
TONE_PALETTES: Dict[str, Dict] = {
    "Fair": {
        "colours": ["#e8b4b8", "#c8d8e4", "#f5e6d3", "#b5c4b1", "#8b7355"],
        "names"  : ["Dusty Rose", "Powder Blue", "Blush Peach", "Sage", "Warm Taupe"],
        "tip"    : "Soft pastels and earthy neutrals complement fair skin beautifully.",
    },
    "Light": {
        "colours": ["#c41e3a", "#2e5fa3", "#228b22", "#8b4513", "#ffffff"],
        "names"  : ["Classic Red", "Royal Blue", "Forest Green", "Sienna", "Crisp White"],
        "tip"    : "Rich jewel tones and bold classics bring out warmth in light skin.",
    },
    "Medium": {
        "colours": ["#ff6b35", "#ffd700", "#9b59b6", "#2ecc71", "#34495e"],
        "names"  : ["Terracotta", "Golden Yellow", "Amethyst", "Emerald", "Slate Blue"],
        "tip"    : "Warm oranges, purples, and deep greens glow against medium skin.",
    },
    "Tan": {
        "colours": ["#e74c3c", "#16a085", "#8e44ad", "#f39c12", "#ecf0f1"],
        "names"  : ["Tomato Red", "Teal", "Deep Purple", "Amber", "Off White"],
        "tip"    : "Bold, saturated hues and warm metallics create stunning contrast.",
    },
    "Brown": {
        "colours": ["#ffd700", "#ff4500", "#00ced1", "#32cd32", "#ffffff"],
        "names"  : ["Gold", "Orange Red", "Dark Turquoise", "Lime Green", "White"],
        "tip"    : "Bright, vivid colours create striking contrast against brown skin.",
    },
    "Dark Brown": {
        "colours": ["#ff69b4", "#00ff7f", "#ff4500", "#daa520", "#e0e0e0"],
        "names"  : ["Hot Pink", "Spring Green", "Orange Red", "Goldenrod", "Silver"],
        "tip"    : "High-contrast brights and rich jewel tones are spectacular on deep brown.",
    },
    "Deep": {
        "colours": ["#fffacd", "#ff1493", "#00bfff", "#adff2f", "#ff8c00"],
        "names"  : ["Lemon Chiffon", "Deep Pink", "Deep Sky Blue", "Yellow Green", "Dark Orange"],
        "tip"    : "Light neons, pastels, and bright whites create beautiful contrast on deep skin.",
    },
}


class SkinToneAnalyzer:
    """Analyses skin tone from a BGR image array."""

    def analyze(self, image_bgr: np.ndarray) -> Dict[str, Any]:
        """
        Detect skin tone from an image.

        Args:
            image_bgr: OpenCV BGR numpy array (the uploaded person photo)

        Returns dict with:
            tone_label    : e.g. "Medium"
            tone_hex      : dominant skin colour hex
            palette       : list of 5 flattering hex colours
            palette_names : list of colour name strings
            tip           : style tip for this tone
            success       : bool
        """
        try:
            # ── 1. Extract upper-body region (avoid background) ───────────
            h, w = image_bgr.shape[:2]
            # Sample from the face/chest area: top 50%, horizontally centered 60%
            x1 = int(w * 0.20)
            x2 = int(w * 0.80)
            y1 = int(h * 0.02)
            y2 = int(h * 0.50)
            roi = image_bgr[y1:y2, x1:x2]

            # ── 2. Skin detection in YCbCr space ──────────────────────────
            ycrcb = cv2.cvtColor(roi, cv2.COLOR_BGR2YCrCb)
            # Standard skin-colour range in YCbCr
            lower = np.array([0,   133,  77], dtype=np.uint8)
            upper = np.array([255, 173, 127], dtype=np.uint8)
            skin_mask = cv2.inRange(ycrcb, lower, upper)

            skin_pixels = roi[skin_mask > 0]
            if len(skin_pixels) < 50:
                # Fallback: use center strip without masking
                skin_pixels = roi.reshape(-1, 3)

            # ── 3. K-Means to find dominant skin colour ───────────────────
            data = skin_pixels.astype(np.float32)
            k = min(3, len(data))
            criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
            _, labels, centers = cv2.kmeans(
                data, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS
            )
            # Pick the cluster with the most pixels
            counts = np.bincount(labels.flatten())
            dominant_bgr = centers[np.argmax(counts)].astype(np.uint8)

            # ── 4. Convert to hex and compute luminance ───────────────────
            b, g, r = int(dominant_bgr[0]), int(dominant_bgr[1]), int(dominant_bgr[2])
            dominant_hex = "#{:02x}{:02x}{:02x}".format(r, g, b)

            # Average Y (luminance) of skin pixels
            avg_y = float(np.mean(ycrcb[:, :, 0][skin_mask > 0])) if np.any(skin_mask > 0) else 180

            # ── 5. Map to MST label ───────────────────────────────────────
            tone_label, tone_hex = self._map_to_mst(avg_y)
            palette_data = TONE_PALETTES.get(tone_label, TONE_PALETTES["Medium"])

            return {
                "success"      : True,
                "tone_label"   : tone_label,
                "tone_hex"     : dominant_hex,   # actual detected hex
                "mst_hex"      : tone_hex,        # reference MST hex
                "palette"      : palette_data["colours"],
                "palette_names": palette_data["names"],
                "tip"          : palette_data["tip"],
            }

        except Exception as e:
            log.warning("Skin tone analysis failed: %s", e)
            return {
                "success"      : False,
                "tone_label"   : "Unknown",
                "tone_hex"     : "#c17d48",
                "mst_hex"      : "#c17d48",
                "palette"      : TONE_PALETTES["Medium"]["colours"],
                "palette_names": TONE_PALETTES["Medium"]["names"],
                "tip"          : TONE_PALETTES["Medium"]["tip"],
            }

    # ── Private Helpers ───────────────────────────────────────────────────

    def _map_to_mst(self, avg_y: float):
        """Map average luminance Y value to MST label + reference hex."""
        for max_y, label, hex_val in MST_BINS:
            if avg_y > max_y:
                return label, hex_val
        return "Deep", "#4a2314"
