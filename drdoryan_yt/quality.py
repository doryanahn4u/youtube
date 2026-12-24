"""Automatic checks that run before a human sees the scripts.

Errors block approval until fixed. Warnings are shown in review.md for the reviewer to judge.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .history import similarity
from .models import Script
from .variation import VariationPlan

GENERIC_PHRASES = [
    "in today's fast-paced world",
    "in today's digital age",
    "game-changer",
    "game changer",
    "revolutionize",
    "revolutionise",
    "unlock the power",
    "unleash the power",
    "delve into",
    "let's dive in",
    "buckle up",
    "the future is here",
    "it's important to note",
    "in conclusion",
    "dunia yang serba pantas",
    "era digital ini",
    "mengubah segalanya",
    "kesimpulannya",
]

MALAY_MARKERS = {
    "dan", "yang", "untuk", "ini", "itu", "dengan", "tidak", "anda", "kita", "ada", "akan",
    "boleh", "dalam", "kepada", "juga", "lebih", "kerana", "jika", "atau", "mereka", "sudah",
}
ENGLISH_MARKERS = {"the", "and", "is", "are", "you", "with", "that", "this", "for", "will", "can", "not"}

_WORD = re.compile(r"[A-Za-z']+")


@dataclass
class Issue:
    level: str  # "error" or "warning"
    message: str

    def __str__(self) -> str:
        return f"{self.level.upper()}: {self.message}"


def narration_words(script: Script) -> int:
    text = " ".join([script.hook] + [s.narration for s in script.sections])
    return len(_WORD.findall(text))


def full_text(script: Script) -> str:
    return " ".join(
        [script.hook, script.call_to_action, script.drdoryan_take_slot, script.shorts_cut]
        + [s.narration for s in script.sections]
    )


def language_ratio(text: str) -> tuple[float, float]:
    words = [w.lower() for w in _WORD.findall(text)]
    if not words:
        return 0.0, 0.0
    ms = sum(w in MALAY_MARKERS for w in words) / len(words)
    en = sum(w in ENGLISH_MARKERS for w in words) / len(words)
    return ms, en


def check_script(script: Script, plan: VariationPlan, recent_topics: list[str] | None = None) -> list[Issue]:
    issues: list[Issue] = []
    lo, hi = plan.word_range
    n = narration_words(script)
    if n < lo * 0.85 or n > hi * 1.15:
        issues.append(Issue("warning", f"[{script.language}] narration is {n} words; target {lo}-{hi}"))

    if len(script.sections) < 3:
        issues.append(Issue("error", f"[{script.language}] only {len(script.sections)} sections; need at least 3"))

    if "DRDORYAN TAKE" not in script.drdoryan_take_slot.upper():
        issues.append(Issue("error", f"[{script.language}] missing the [DRDORYAN TAKE: ...] slot for the human perspective"))

    lowered = full_text(script).lower()
    for phrase in GENERIC_PHRASES:
        if phrase in lowered:
            issues.append(Issue("warning", f"[{script.language}] generic phrase '{phrase}', rewrite it"))

    if "http" not in script.description and "source" not in script.description.lower() and "sumber" not in script.description.lower():
        issues.append(Issue("warning", f"[{script.language}] description lists no sources"))

    for t in script.title_options:
        if len(t) > 70:
            issues.append(Issue("warning", f"[{script.language}] title over 70 characters: {t}"))

    ms, en = language_ratio(full_text(script))
    if script.language == "ms" and ms < en:
        issues.append(Issue("error", "[ms] Malay script reads mostly like English"))
    if script.language == "en" and en < ms:
        issues.append(Issue("error", "[en] English script reads mostly like Malay"))

    for prev in recent_topics or []:
        for t in script.title_options[:1]:
            if similarity(t, prev) >= 0.6:
                issues.append(Issue("warning", f"[{script.language}] title is close to a recent video: {prev}"))
    return issues


def check_pair(en: Script, ms: Script) -> list[Issue]:
    issues: list[Issue] = []
    if ms.hook.strip().lower() == en.hook.strip().lower():
        issues.append(Issue("error", "[ms] hook is identical to English; localise it"))
    if len(ms.sections) and len(en.sections):
        ratio = narration_words(ms) / max(narration_words(en), 1)
        if ratio < 0.6 or ratio > 1.8:
            issues.append(Issue("warning", f"Malay/English length ratio {ratio:.2f} looks off"))
    return issues
