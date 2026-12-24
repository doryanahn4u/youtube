"""Per-video variation plan.

YouTube's 2026 YPP rules do not monetise mass-produced, repetitive or templated AI videos.
So every day gets a different combination of format, hook, structure, visual style and
local example, chosen so the same format does not come back within the cooldown window.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import asdict, dataclass
from datetime import date

FORMATS = {
    "explainer": "Plain-language explainer that builds one clear mental model, with an analogy from daily life in Malaysia.",
    "myth_vs_fact": "Three common myths about the topic, each checked against evidence.",
    "local_case_study": "One real or clearly-labelled illustrative case from Malaysia/SEA, followed from problem to result.",
    "how_to": "Step-by-step practical guide the viewer can try today, with a safety or privacy check at the end.",
    "news_analysis": "What happened, who it affects in SEA, what to watch next. Separates fact from speculation.",
    "comparison": "Side-by-side comparison of two tools, policies or countries, ending with who should choose what.",
    "viewer_question": "Answers one realistic viewer question in depth, as if from the comments section.",
    "future_scenario": "Three plausible scenarios for the next 2-5 years, each with signals to watch. Labelled as speculation.",
}

HOOKS = {
    "surprising_number": "Open with one surprising, sourced number.",
    "local_scene": "Open with a short concrete scene: a stall owner in Penang, a student in Shah Alam, a nurse in Kuching.",
    "direct_question": "Open with a direct question the viewer has probably asked themselves.",
    "common_mistake": "Open with a mistake many people make about this topic.",
    "before_after": "Open with a quick before-and-after contrast.",
    "bold_claim": "Open with a bold but defensible claim, then promise the evidence.",
}

VISUAL_STYLES = [
    "clean motion-graphics with a teal and white palette",
    "screen-recording walkthrough with zoom-ins",
    "map-based storytelling across Southeast Asia",
    "whiteboard-style hand-drawn animation",
    "kinetic typography with data charts",
    "stock b-roll of Malaysian city and kampung life with captions",
]

LENGTHS = {
    "short_long": (450, 650),   # ~3-4 min main video
    "standard": (700, 1000),    # ~5-6.5 min
    "deep": (1000, 1350),       # ~7-9 min
}

LOCAL_LENSES = [
    "small business owners (SME / peniaga kecil)",
    "university and SPM students",
    "office workers in Klang Valley",
    "parents and families",
    "civil servants and public services",
    "freelancers and gig workers",
    "healthcare workers",
    "farmers and rural communities",
]


@dataclass
class VariationPlan:
    format: str
    format_brief: str
    hook: str
    hook_brief: str
    visual_style: str
    length: str
    word_range: tuple[int, int]
    local_lens: str

    def to_dict(self) -> dict:
        d = asdict(self)
        d["word_range"] = list(self.word_range)
        return d


def plan_for(day: date, recent: list[dict], format_cooldown_days: int = 3) -> VariationPlan:
    """Deterministic per day (same date gives same plan), while avoiding recent repeats."""
    seed = int(hashlib.sha256(day.isoformat().encode()).hexdigest(), 16)
    rng = random.Random(seed)

    recent_sorted = sorted(recent, key=lambda e: e["date"], reverse=True)
    blocked_formats = {e.get("variation", {}).get("format") for e in recent_sorted[:format_cooldown_days]}
    blocked_hooks = {e.get("variation", {}).get("hook") for e in recent_sorted[:2]}
    blocked_visual = {e.get("variation", {}).get("visual_style") for e in recent_sorted[:2]}
    blocked_lens = {e.get("variation", {}).get("local_lens") for e in recent_sorted[:3]}

    def pick(options, blocked):
        allowed = [o for o in options if o not in blocked] or list(options)
        return rng.choice(sorted(allowed))

    fmt = pick(FORMATS.keys(), blocked_formats)
    hook = pick(HOOKS.keys(), blocked_hooks)
    visual = pick(VISUAL_STYLES, blocked_visual)
    lens = pick(LOCAL_LENSES, blocked_lens)
    length = rng.choice(sorted(LENGTHS))
    return VariationPlan(
        format=fmt,
        format_brief=FORMATS[fmt],
        hook=hook,
        hook_brief=HOOKS[hook],
        visual_style=visual,
        length=length,
        word_range=LENGTHS[length],
        local_lens=lens,
    )
