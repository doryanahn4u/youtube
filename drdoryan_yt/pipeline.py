"""The daily run: candidates -> variation plan -> topic -> EN script -> MS script -> checks -> review folder."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from .config import Config
from .history import History
from .llm import Writer, dump
from .models import Script, TopicBrief
from .quality import Issue, check_pair, check_script
from .render import review_md, script_md
from .sources import collect_candidates
from .variation import VariationPlan, plan_for


class AlreadyApproved(RuntimeError):
    pass


def day_dir(cfg: Config, day: str) -> Path:
    return cfg.output_dir / day


def read_status(folder: Path) -> dict:
    p = folder / "status.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def write_status(folder: Path, status: dict) -> None:
    (folder / "status.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")


def run_checks(en: Script, ms: Script, plan: VariationPlan, recent_topics: list[str]) -> list[Issue]:
    return check_script(en, plan, recent_topics) + check_script(ms, plan, recent_topics) + check_pair(en, ms)


def run_day(cfg: Config, writer: Writer, today: date, offline: bool = False, force: bool = False, dry_run: bool = False) -> Path:
    day = today.isoformat()
    folder = day_dir(cfg, day)
    existing = read_status(folder)
    if existing.get("status") == "approved" and not force:
        raise AlreadyApproved(f"{day} is already approved; use --force to regenerate")

    history = History(cfg.history_file)
    h = cfg.history
    recent = history.recent(today, int(h["lookback_days"]))
    recent_topics = [e["topic"] for e in recent]

    candidates = collect_candidates(cfg, offline=offline)
    fresh = [
        c
        for c in candidates
        if not history.too_similar(c.title, today, int(h["lookback_days"]), float(h["max_topic_similarity"]))
    ]
    if not fresh:
        raise RuntimeError("No new topic candidates. Add topics to config/topic_bank.toml.")
    print(f"[pipeline] {len(fresh)} candidates after removing {len(candidates) - len(fresh)} recent repeats")

    plan = plan_for(today, recent, int(h.get("format_cooldown_days", 3)))
    print(f"[pipeline] variation: {plan.format} / {plan.hook} / {plan.local_lens}")

    brief: TopicBrief = writer.choose_topic(fresh, plan, recent_topics, today)
    if not 0 <= brief.chosen_candidate_index < len(fresh):
        brief.chosen_candidate_index = 0
    print(f"[pipeline] topic: {brief.working_title}")

    en = writer.write_script(brief, plan, "en")
    ms = writer.write_script(brief, plan, "ms", reference=en)
    issues = run_checks(en, ms, plan, recent_topics)

    folder.mkdir(parents=True, exist_ok=True)
    (folder / "brief.json").write_text(dump(brief), encoding="utf-8")
    (folder / "plan.json").write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "candidates.json").write_text(
        json.dumps([c.model_dump() for c in fresh], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for s in (en, ms):
        (folder / f"script_{s.language}.json").write_text(dump(s), encoding="utf-8")
        (folder / f"script_{s.language}.md").write_text(script_md(s), encoding="utf-8")
    (folder / "review.md").write_text(review_md(day, brief, plan, issues, dry_run=dry_run), encoding="utf-8")
    write_status(
        folder,
        {
            "date": day,
            "status": "dry_run" if dry_run else "pending_review",
            "topic": brief.working_title,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "errors": [str(i) for i in issues if i.level == "error"],
            "warnings": [str(i) for i in issues if i.level == "warning"],
        },
    )

    if not dry_run:
        history.record(
            {
                "date": day,
                "topic": brief.working_title,
                "variation": plan.to_dict(),
                "status": "pending_review",
            }
        )
        history.save()
    return folder
