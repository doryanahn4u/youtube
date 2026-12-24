"""Command line: run / check / list / approve / reject."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo

from .config import load_config
from .review import ReviewError, approve, list_days, recheck, reject


def _today(cfg) -> date:
    return datetime.now(ZoneInfo(cfg.schedule.get("timezone", "Asia/Kuala_Lumpur"))).date()


def _read_note(text: str | None, path: str | None) -> str:
    if path:
        with open(path, encoding="utf-8") as f:
            return f.read()
    return text or ""


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="drdoryan_yt", description="DrDoryan daily AI scripts (stage 1)")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="make today's topic and EN/MS scripts")
    r.add_argument("--date", help="YYYY-MM-DD (default: today in Malaysia)")
    r.add_argument("--dry-run", action="store_true", help="no API key needed; placeholder text only")
    r.add_argument("--offline", action="store_true", help="skip news feeds; use config/topic_bank.toml")
    r.add_argument("--force", action="store_true", help="regenerate even if already approved")

    c = sub.add_parser("check", help="re-run checks after editing a day's JSON scripts")
    c.add_argument("--date", required=True)

    sub.add_parser("list", help="show every day and its review status")

    a = sub.add_parser("approve", help="approve a day after human review")
    a.add_argument("--date", required=True)
    a.add_argument("--take-en", help="your own perspective, in English")
    a.add_argument("--take-en-file")
    a.add_argument("--take-ms", help="your own perspective, in Malay")
    a.add_argument("--take-ms-file")
    a.add_argument("--reviewer", default="DrDoryan")

    j = sub.add_parser("reject", help="reject a day")
    j.add_argument("--date", required=True)
    j.add_argument("--reason", required=True)

    args = p.parse_args(argv)
    cfg = load_config()

    try:
        if args.cmd == "run":
            from .pipeline import AlreadyApproved, run_day

            day = date.fromisoformat(args.date) if args.date else _today(cfg)
            if args.dry_run:
                from .llm import StubWriter

                writer = StubWriter()
            else:
                if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
                    print("Note: ANTHROPIC_API_KEY is not set; trying a saved `ant auth login` profile.")
                from .llm import ClaudeWriter

                writer = ClaudeWriter(cfg)
            try:
                folder = run_day(cfg, writer, day, offline=args.offline, force=args.force, dry_run=args.dry_run)
            except AlreadyApproved as e:
                print(e)
                return 1
            print(f"Done. Review here: {folder / 'review.md'}")
        elif args.cmd == "check":
            issues = recheck(cfg, args.date)
            print("\n".join(issues) or "No issues found.")
        elif args.cmd == "list":
            for s in list_days(cfg):
                print(f"{s.get('date')}  {s.get('status'):15}  {s.get('topic')}")
        elif args.cmd == "approve":
            approve(
                cfg,
                args.date,
                _read_note(args.take_en, args.take_en_file),
                _read_note(args.take_ms, args.take_ms_file),
                args.reviewer,
            )
            print(f"{args.date} approved. Ready for stage 2 (voice and video).")
        elif args.cmd == "reject":
            reject(cfg, args.date, args.reason)
            print(f"{args.date} rejected.")
    except ReviewError as e:
        print(f"Not done: {e}", file=sys.stderr)
        return 2
    return 0
