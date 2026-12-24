"""Remembers what was already made so topics and formats do not repeat."""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

_WORD = re.compile(r"[a-z0-9]+")
_STOP = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "is", "are", "how",
    "what", "why", "ai", "can", "you", "your", "it", "its", "this", "that", "from", "by", "at",
    "as", "be", "will", "about", "new", "dan", "di", "yang", "untuk", "ke", "dari",
}


def keywords(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 2}


def similarity(a: str, b: str) -> float:
    ka, kb = keywords(a), keywords(b)
    if not ka or not kb:
        return 0.0
    return len(ka & kb) / len(ka | kb)


class History:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.entries: list[dict] = []
        if self.path.exists():
            self.entries = json.loads(self.path.read_text(encoding="utf-8"))

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.entries, ensure_ascii=False, indent=2), encoding="utf-8")

    def recent(self, today: date, days: int) -> list[dict]:
        cutoff = (today - timedelta(days=days)).isoformat()
        return [e for e in self.entries if cutoff <= e["date"] < today.isoformat()]

    def too_similar(self, title: str, today: date, days: int, threshold: float) -> dict | None:
        for e in self.recent(today, days):
            if similarity(title, e["topic"]) >= threshold:
                return e
        return None

    def record(self, entry: dict) -> None:
        self.entries = [e for e in self.entries if e["date"] != entry["date"]]
        self.entries.append(entry)
        self.entries.sort(key=lambda e: e["date"])

    def update_status(self, day: str, status: str) -> None:
        for e in self.entries:
            if e["date"] == day:
                e["status"] = status
