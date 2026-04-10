"""
outfit_recommender.py — Rule-Based Hybrid Outfit Recommender
=============================================================
Recommends clothing combinations using:
  1.  Color Harmony rules (complementary, analogous, neutral pairing)
  2.  Occasion tags (casual, formal, party, sport, beach, date)
  3.  Season suggestions
  4.  Gender-specific style notes

No TensorFlow / heavy ML dependency — runs fully with OpenCV + NumPy.

Usage:
    from modules.outfit_recommender import OutfitRecommender
    rec = OutfitRecommender(catalog)
    result = rec.recommend(gender="female", occasion="party", base_item_id="female_top_1.png")
"""

import random
import logging
from typing import List, Dict, Any, Optional

log = logging.getLogger(__name__)


# ── Color Family Definitions ──────────────────────────────────────────────────
# Items are tagged with a dominant color family based on their name keywords.

COLOR_KEYWORDS = {
    "white"  : ["white", "ivory", "cream", "pearl", "off-white", "ecru"],
    "black"  : ["black", "ebony", "onyx", "charcoal", "noir"],
    "blue"   : ["blue", "navy", "denim", "cobalt", "cerulean", "indigo", "azure"],
    "red"    : ["red", "crimson", "scarlet", "burgundy", "maroon", "wine"],
    "green"  : ["green", "olive", "sage", "emerald", "forest", "khaki", "army"],
    "yellow" : ["yellow", "gold", "mustard", "lemon", "amber", "honey"],
    "pink"   : ["pink", "blush", "rose", "coral", "fuchsia", "magenta", "salmon"],
    "purple" : ["purple", "violet", "lavender", "plum", "mauve", "lilac"],
    "orange" : ["orange", "terracotta", "rust", "peach"],
    "brown"  : ["brown", "tan", "camel", "beige", "chocolate", "taupe", "coffee"],
    "grey"   : ["grey", "gray", "silver", "ash", "slate"],
    "neutral": ["neutral", "floral", "stripe", "pattern", "print", "graphic"],
}

# Color harmony pairs: what goes well together
COLOR_HARMONY: Dict[str, List[str]] = {
    "white"  : ["black", "blue", "red", "green", "yellow", "pink", "purple", "orange", "brown", "grey"],
    "black"  : ["white", "red", "yellow", "grey", "blue", "pink", "green"],
    "blue"   : ["white", "grey", "brown", "orange", "yellow", "black", "pink"],
    "red"    : ["white", "black", "grey", "blue", "navy", "neutral"],
    "green"  : ["white", "brown", "blue", "yellow", "beige", "neutral"],
    "yellow" : ["white", "black", "grey", "blue", "green", "brown"],
    "pink"   : ["white", "black", "grey", "blue", "green", "neutral"],
    "purple" : ["white", "grey", "black", "yellow", "green", "neutral"],
    "orange" : ["blue", "white", "black", "brown", "green"],
    "brown"  : ["white", "blue", "green", "orange", "beige", "neutral"],
    "grey"   : ["white", "black", "blue", "pink", "red", "yellow"],
    "neutral": ["white", "black", "blue", "grey", "brown", "green", "pink"],
}

# Occasion tags and associated style keywords
OCCASION_STYLES: Dict[str, Dict] = {
    "casual"  : {
        "tags"    : ["casual", "relaxed", "everyday", "comfy", "laid-back"],
        "top_kw"  : ["t-shirt", "tee", "casual", "linen", "crop", "basic", "polo", "blouse"],
        "bottom_kw": ["jeans", "chinos", "shorts", "skirt", "jogger", "leggings"],
        "note"    : "Keep it relaxed — mix comfortable basics with fun accessories.",
    },
    "formal"  : {
        "tags"    : ["formal", "office", "work", "professional", "business", "corporate"],
        "top_kw"  : ["oxford", "button", "blazer", "shirt", "blouse", "polo", "formal"],
        "bottom_kw": ["chinos", "trousers", "pencil", "midi", "slacks"],
        "note"    : "Opt for structured silhouettes in neutral or classic tones.",
    },
    "party"   : {
        "tags"    : ["party", "night out", "club", "evening", "cocktail", "celebrate"],
        "top_kw"  : ["sequin", "evening", "elegant", "cocktail", "satin", "blazer"],
        "bottom_kw": ["mini", "skirt", "dress", "flare", "leather", "slim"],
        "note"    : "Go bold — statement pieces with a touch of shimmer or bold color work best.",
    },
    "sport"   : {
        "tags"    : ["sport", "gym", "workout", "athletic", "active", "training", "running"],
        "top_kw"  : ["sport", "athletic", "dry-fit", "compression", "tank", "tee"],
        "bottom_kw": ["jogger", "shorts", "track", "leggings", "sweatpants"],
        "note"    : "Prioritise breathable fabrics and flexible fits.",
    },
    "beach"   : {
        "tags"    : ["beach", "summer", "vacation", "holiday", "resort", "pool"],
        "top_kw"  : ["floral", "tropical", "linen", "crop", "summer", "breezy"],
        "bottom_kw": ["shorts", "skirt", "midi", "sarong", "linen"],
        "note"    : "Light fabrics in vibrant prints or pastels are your best friends.",
    },
    "date"    : {
        "tags"    : ["date", "romantic", "dinner", "outing"],
        "top_kw"  : ["elegant", "blouse", "floral", "satin", "linen", "button"],
        "bottom_kw": ["midi", "flare", "slim", "chinos", "pleated"],
        "note"    : "Strike the perfect balance between polished and approachable.",
    },
}


class OutfitRecommender:
    """
    Rule-based outfit recommender.

    Scores each catalog item by:
      - Color harmony with the selected base item
      - Occasion style tag matching
      - Category balance (top ↔ bottom pairing)
    """

    def __init__(self, catalog: List[Dict]):
        """
        Args:
            catalog: List of dicts from clothing_catalog.json
                     Each dict has: id, name, category, gender, thumbnail
        """
        self._catalog = catalog

    # ── Public API ────────────────────────────────────────────────────────

    def recommend(
        self,
        gender: str,
        occasion: str = "casual",
        base_item_id: Optional[str] = None,
        count: int = 6,
    ) -> Dict[str, Any]:
        """
        Generate outfit recommendations.

        Args:
            gender       : "male" or "female"
            occasion     : one of the OCCASION_STYLES keys
            base_item_id : ID of selected clothing (optional anchor for color harmony)
            count        : number of items to return

        Returns dict with:
            items    : list of recommended catalog items (with score + reason)
            note     : style tip for this occasion
            occasion : confirmed occasion label
        """
        gender  = gender.lower().strip()
        occ     = occasion.lower().strip()
        if occ not in OCCASION_STYLES:
            occ = "casual"

        style = OCCASION_STYLES[occ]

        # ── Filter to this gender ─────────────────────────────────────────
        pool = [item for item in self._catalog if item.get("gender", "").lower() == gender]
        if not pool:
            return {"items": [], "note": style["note"], "occasion": occ}

        # ── Detect base item color family ─────────────────────────────────
        base_color = None
        if base_item_id:
            base_item = next((i for i in pool if i["id"] == base_item_id), None)
            if base_item:
                base_color = self._detect_color(base_item["name"])

        # ── Score each item ───────────────────────────────────────────────
        scored = []
        for item in pool:
            if base_item_id and item["id"] == base_item_id:
                continue  # don't recommend the same item

            score = 0.0
            reasons = []

            item_color = self._detect_color(item["name"])

            # Color harmony score
            if base_color and item_color:
                compatible = COLOR_HARMONY.get(base_color, [])
                if item_color in compatible:
                    score += 3.0
                    reasons.append(f"{item_color.title()} pairs well with {base_color}")
                elif item_color == base_color:
                    score += 1.0
                    reasons.append("Tonal monochromatic look")

            # Occasion style keyword match
            category = item.get("category", "top")
            name_lower = item["name"].lower()
            kw_list = style["top_kw"] if category == "top" else style.get("bottom_kw", [])
            for kw in kw_list:
                if kw in name_lower:
                    score += 2.0
                    reasons.append(f"Great for {occ} occasions")
                    break

            # Slight random tiebreaker for variety
            score += random.uniform(0, 0.5)

            reasons = reasons or [f"Stylish pick for {occ}"]
            scored.append((score, item, reasons[0]))

        # ── Sort by score and return top results ──────────────────────────
        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for score, item, reason in scored[:count]:
            enriched = dict(item)
            enriched["reason"] = reason
            enriched["score"]  = round(score, 2)
            results.append(enriched)

        return {
            "items"   : results,
            "note"    : style["note"],
            "occasion": occ,
            "tip"     : self._seasonal_tip(),
        }

    def get_occasions(self) -> List[str]:
        """Return list of all supported occasion strings."""
        return list(OCCASION_STYLES.keys())

    # ── Private Helpers ───────────────────────────────────────────────────

    def _detect_color(self, name: str) -> Optional[str]:
        """Infer dominant color family from item name string."""
        name_lower = name.lower()
        for color_family, keywords in COLOR_KEYWORDS.items():
            for kw in keywords:
                if kw in name_lower:
                    return color_family
        return "neutral"

    def _seasonal_tip(self) -> str:
        """Return a seasonal style tip (could be improved with real date check)."""
        tips = [
            "Layer lightweight fabrics for easy transitions between temperatures.",
            "Accessorise with a belt or minimal jewellery to elevate any look.",
            "Neutral bases with one statement piece create a balanced, stylish outfit.",
            "A well-fitted silhouette always looks more polished regardless of price.",
            "Mix textures — pair smooth fabrics with denim or linen for visual interest.",
        ]
        return random.choice(tips)
