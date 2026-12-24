"""Loads config/channel.toml and config/topic_bank.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Config:
    root: Path
    brand: dict
    model: dict
    schedule: dict
    history: dict
    review: dict
    sources: dict
    topic_bank: list[dict] = field(default_factory=list)

    @property
    def output_dir(self) -> Path:
        return self.root / "output"

    @property
    def history_file(self) -> Path:
        return self.root / "data" / "history.json"


def load_config(root: Path | None = None) -> Config:
    root = Path(root) if root else ROOT
    with open(root / "config" / "channel.toml", "rb") as f:
        raw = tomllib.load(f)
    bank_path = root / "config" / "topic_bank.toml"
    bank: list[dict] = []
    if bank_path.exists():
        with open(bank_path, "rb") as f:
            bank = tomllib.load(f).get("topic", [])
    return Config(
        root=root,
        brand=raw["brand"],
        model=raw["model"],
        schedule=raw.get("schedule", {"timezone": "Asia/Kuala_Lumpur"}),
        history=raw["history"],
        review=raw["review"],
        sources=raw.get("sources", {"feeds": [], "max_items_per_feed": 10}),
        topic_bank=bank,
    )
