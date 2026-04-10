"""
stylist.py — AI Text Stylist for Smart Fit
==========================================
Parses natural-language text like "beach vacation" or "office meeting"
and maps it to outfit suggestions from the clothing catalog.

Uses keyword NLU (no external LLM required — fully offline).

Usage:
    from modules.stylist import AIStylist
    stylist = AIStylist(catalog)
    result  = stylist.suggest("I have a beach party this weekend", gender="female")
"""

import re
import logging
from typing import List, Dict, Any, Optional

log = logging.getLogger(__name__)


# ── Intent → Occasion Mapping ────────────────────────────────────────────────
INTENT_PATTERNS = [
    # (regex pattern, detected_occasion, detected_vibe)
    (r"\bbeach|pool|swim|resort|holiday|vacation|tropical\b",   "beach",  "relaxed"),
    (r"\bgym|workout|sport|athletic|run|training|yoga\b",       "sport",  "active"),
    (r"\boffice|work|meeting|corporate|business|professional\b","formal", "polished"),
    (r"\bparty|club|night out|bar|cocktail|gala|celebrate\b",   "party",  "bold"),
    (r"\bdate|dinner|romantic|anniversary|valentine\b",          "date",   "elegant"),
    (r"\bcasual|everyday|weekend|chill|relax|hangout\b",         "casual", "easy"),
    (r"\bwedding|ceremony|formal event|prom|graduation\b",       "formal", "festive"),
    (r"\bbarbecue|bbq|picnic|outdoor|nature|hiking\b",           "casual", "outdoorsy"),
]

# Canned style responses per occasion + vibe
STYLE_RESPONSES: Dict[str, List[str]] = {
    "beach"  : [
        "✨ For a beach look, go with light floral or tropical prints.",
        "🌊 Breezy linen tops paired with relaxed bottoms nail beach-day vibes.",
        "🌺 Bright colours and flowy fabrics are your best beach companions.",
    ],
    "sport"  : [
        "💪 Keep it functional — pick breathable, flexible pieces.",
        "🏃 Go for fitted tops with moisture-wicking bottoms for best performance.",
        "🎽 A monochrome athletic set looks sharp and stays practical.",
    ],
    "formal" : [
        "👔 Structure is key — opt for clean cuts and classic colours.",
        "✅ A well-fitted button-down or blouse with tailored bottoms always wins.",
        "🖤 Neutral tones like navy, black or grey project confidence and polish.",
    ],
    "party"  : [
        "🎉 Don't hold back — bold colours, shimmer or statement prints are perfect.",
        "✨ A sleek dress or a sharp blazer-and-slim-fit combo turns heads.",
        "🌟 Go for accessories that pop — the outfit does the talking.",
    ],
    "date"   : [
        "❤️ Effortlessly stylish wins — an elegant blouse or crisp floral combo is lovely.",
        "🌹 Strike the polished-yet-approachable balance with soft tones and good fit.",
        "💫 A dress or a well-fitted shirt with chinos never disappoints.",
    ],
    "casual" : [
        "😎 A great casual look is all about ease — comfy cuts in flattering colours.",
        "👟 Mix basics smartly: a solid tee + well-fitted jeans is timeless.",
        "🙌 Layer lightly and let comfort lead the way.",
    ],
}

# Gender-specific style tips
GENDER_TIPS: Dict[str, str] = {
    "female": "Pro tip: A statement bag or minimal jewellery elevates any look instantly.",
    "male"  : "Pro tip: Make sure your clothes fit well — tailoring makes the biggest difference.",
}


class AIStylist:
    """
    Keyword-based AI Stylist that interprets free-text prompts and returns
    outfit suggestions with a curated list of catalog items.
    """

    def __init__(self, catalog: List[Dict]):
        """
        Args:
            catalog: Full clothing catalog list (all genders, all categories).
        """
        self._catalog = catalog

    # ── Public API ────────────────────────────────────────────────────────

    def suggest(
        self,
        text: str,
        gender: str = "female",
        count: int = 4,
    ) -> Dict[str, Any]:
        """
        Parse prompt text and return outfit suggestions.

        Args:
            text   : Free-form user input, e.g. "I need something for a beach party"
            gender : "male" or "female"
            count  : max number of catalog items to return

        Returns dict:
            occasion       : detected occasion string
            vibe           : secondary vibe label
            style_tip      : AI-generated style sentence
            gender_tip     : gender-specific advice
            items          : list of catalog item dicts
            understood_as  : human-readable summary of what was parsed
        """
        text   = text.strip()
        gender = gender.lower().strip()

        if not text:
            return self._fallback(gender, count)

        # ── Detect intent ─────────────────────────────────────────────────
        occasion, vibe = self._parse_intent(text)

        # ── Pick style tip ────────────────────────────────────────────────
        tips      = STYLE_RESPONSES.get(occasion, STYLE_RESPONSES["casual"])
        style_tip = tips[hash(text) % len(tips)]

        # ── Select matching catalog items ─────────────────────────────────
        items = self._pick_items(gender, occasion, count)

        return {
            "occasion"      : occasion,
            "vibe"          : vibe,
            "style_tip"     : style_tip,
            "gender_tip"    : GENDER_TIPS.get(gender, ""),
            "items"         : items,
            "understood_as" : f"{vibe.title()} {occasion} look for {gender}",
            "query"         : text,
        }

    # ── Private Helpers ───────────────────────────────────────────────────

    def _parse_intent(self, text: str):
        """Return (occasion, vibe) based on keyword matching."""
        text_lower = text.lower()
        for pattern, occasion, vibe in INTENT_PATTERNS:
            if re.search(pattern, text_lower):
                return occasion, vibe
        return "casual", "easy"

    def _pick_items(self, gender: str, occasion: str, count: int) -> List[Dict]:
        """Select catalog items relevant to the occasion."""
        from modules.outfit_recommender import OCCASION_STYLES

        pool = [
            item for item in self._catalog
            if item.get("gender", "").lower() == gender
        ]

        style = OCCASION_STYLES.get(occasion, OCCASION_STYLES["casual"])
        kw_top    = style.get("top_kw", [])
        kw_bottom = style.get("bottom_kw", [])
        all_kw    = kw_top + kw_bottom

        # Score items by keyword match
        scored = []
        for item in pool:
            name_lower = item["name"].lower()
            score = sum(1 for kw in all_kw if kw in name_lower)
            scored.append((score, item))

        scored.sort(key=lambda x: x[0], reverse=True)

        # Return top items regardless of zero score (still valid suggestions)
        result = [item for _, item in scored[:count]]

        # If not enough, backfill from the rest
        if len(result) < count:
            remaining = [item for _, item in scored[count:]]
            result += remaining[: count - len(result)]

        return result

    def _fallback(self, gender: str, count: int) -> Dict[str, Any]:
        """Fallback when no input given."""
        pool = [i for i in self._catalog if i.get("gender", "").lower() == gender]
        return {
            "occasion"      : "casual",
            "vibe"          : "easy",
            "style_tip"     : "😊 Tell me where you're going and I'll find the perfect outfit!",
            "gender_tip"    : GENDER_TIPS.get(gender, ""),
            "items"         : pool[:count],
            "understood_as" : "General suggestion",
            "query"         : "",
        }
