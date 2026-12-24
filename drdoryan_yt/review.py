"""Human review gate. Only approved days move on to stage 2 (voice, video, upload)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from .config import Config
from .history import History
from .models import Script
from .pipeline import day_dir, read_status, run_checks, write_status
from .render import script_md
from .variation import VariationPlan

_UNTICKED = re.compile(r"^- \[ \] ", re.MULTILINE)


class ReviewError(RuntimeError):
    pass


def _load(cfg: Config, day: str):
    folder = day_dir(cfg, day)
    if not (folder / "status.json").exists():
        raise ReviewError(f"No scripts for {day}. Run the pipeline first.")
    en = Script.model_validate_json((folder / "script_en.json").read_text(encoding="utf-8"))
    ms = Script.model_validate_json((folder / "script_ms.json").read_text(encoding="utf-8"))
    p = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    p["word_range"] = tuple(p["word_range"])
    return folder, en, ms, VariationPlan(**p)


def recheck(cfg: Config, day: str) -> list[str]:
    """Re-runs checks after the reviewer edited the JSON scripts, and refreshes the Markdown."""
    folder, en, ms, plan = _load(cfg, day)
    issues = run_checks(en, ms, plan, [])
    for s in (en, ms):
        (folder / f"script_{s.language}.md").write_text(script_md(s), encoding="utf-8")
    status = read_status(folder)
    status["errors"] = [str(i) for i in issues if i.level == "error"]
    status["warnings"] = [str(i) for i in issues if i.level == "warning"]
    write_status(folder, status)
    return [str(i) for i in issues]


def list_days(cfg: Config) -> list[dict]:
    if not cfg.output_dir.exists():
        return []
    return [read_status(d) for d in sorted(cfg.output_dir.iterdir()) if (d / "status.json").exists()]


def approve(cfg: Config, day: str, note_en: str, note_ms: str, reviewer: str) -> None:
    folder, en, ms, _ = _load(cfg, day)
    status = read_status(folder)
    if status.get("status") == "dry_run":
        raise ReviewError("Dry-run output is placeholder text and cannot be approved.")
    if status.get("errors"):
        raise ReviewError("Fix these errors first (edit the JSON, then run check):\n" + "\n".join(status["errors"]))
    review = (folder / "review.md").read_text(encoding="utf-8")
    unticked = len(_UNTICKED.findall(review))
    if unticked:
        raise ReviewError(f"{unticked} checklist item(s) in review.md are not ticked yet.")
    min_chars = int(cfg.review.get("min_human_note_chars", 40))
    for label, note in (("English", note_en), ("Malay", note_ms)):
        if len(note.strip()) < min_chars:
            raise ReviewError(
                f"The {label} DrDoryan take must be at least {min_chars} characters of your own perspective."
            )

    # The human's own words replace the placeholder slot in both scripts.
    en.drdoryan_take_slot = note_en.strip()
    ms.drdoryan_take_slot = note_ms.strip()
    for s in (en, ms):
        (folder / f"script_{s.language}.json").write_text(
            json.dumps(s.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (folder / f"script_{s.language}.md").write_text(script_md(s), encoding="utf-8")

    status.update(
        {
            "status": "approved",
            "approved_by": reviewer,
            "approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    )
    write_status(folder, status)
    _sync_history(cfg, day, "approved")


def reject(cfg: Config, day: str, reason: str) -> None:
    folder = day_dir(cfg, day)
    status = read_status(folder)
    if not status:
        raise ReviewError(f"No scripts for {day}.")
    status.update({"status": "rejected", "reject_reason": reason})
    write_status(folder, status)
    _sync_history(cfg, day, "rejected")


def _sync_history(cfg: Config, day: str, value: str) -> None:
    h = History(cfg.history_file)
    h.update_status(day, value)
    h.save()
