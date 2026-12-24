"""Writes human-readable Markdown for the reviewer."""

from __future__ import annotations

from .models import Script, TopicBrief
from .quality import Issue
from .variation import VariationPlan

CHECKLIST = [
    "Facts and numbers checked against the listed sources (no invented statistics, names or quotes)",
    "Malaysia/SEA examples are true, or clearly labelled as illustrative",
    "The Malay script reads naturally to a Malaysian (not a literal translation)",
    "The video teaches something specific; it is not generic or repetitive",
    "No medical, legal or financial instructions; nothing unsafe or misleading",
    "Title and thumbnail text match what the video actually delivers",
    "Disclosure: if realistic AI visuals or voice are used, mark 'altered or synthetic content' at upload",
]


def script_md(script: Script) -> str:
    lang = "English" if script.language == "en" else "Bahasa Melayu"
    lines = [f"# {lang} script", "", "## Title options"]
    lines += [f"{i + 1}. {t}" for i, t in enumerate(script.title_options)]
    lines += ["", f"**Thumbnail text:** {script.thumbnail_text}", "", "## Hook", script.hook, ""]
    for s in script.sections:
        lines += [f"## {s.heading}", s.narration, "", f"> Visual: {s.visual}"]
        if s.on_screen_text:
            lines.append(f"> On-screen text: {s.on_screen_text}")
        lines.append("")
    lines += ["## DrDoryan take", script.drdoryan_take_slot, "", "## Call to action", script.call_to_action, ""]
    lines += ["## Shorts cut (45-55 s)", script.shorts_cut, ""]
    lines += ["## Description", script.description, "", "## Tags", ", ".join(script.tags), ""]
    return "\n".join(lines)


def review_md(day: str, brief: TopicBrief, plan: VariationPlan, issues: list[Issue], dry_run: bool = False) -> str:
    status_line = (
        "Status: **dry run**. Placeholder text to test the setup; it can never be approved or uploaded."
        if dry_run
        else "Status: **pending review**. Nothing from this folder may be uploaded until it is approved."
    )
    lines = [
        f"# Review for {day}: {brief.working_title}",
        "",
        status_line,
        "",
        "## Topic",
        f"- Angle: {brief.angle}",
        f"- Why now: {brief.why_now}",
        f"- Southeast Asia link: {brief.sea_relevance}",
        "- Sources: " + ", ".join(brief.sources),
        f"- Risk notes: {brief.risk_notes or 'none'}",
        "",
        "## Today's variation (differs from recent days)",
        f"- Format: {plan.format}",
        f"- Hook: {plan.hook}",
        f"- Visual style: {plan.visual_style}",
        f"- Local lens: {plan.local_lens}",
        f"- Length: {plan.length} ({plan.word_range[0]}-{plan.word_range[1]} words)",
        "",
        "## Automatic checks",
    ]
    lines += [f"- {i}" for i in issues] or ["- No issues found."]
    lines += [
        "",
        "## Reviewer checklist",
        "Tick every box (change `[ ]` to `[x]`) after checking, then run the approve command.",
        "",
    ]
    lines += [f"- [ ] {c}" for c in CHECKLIST]
    lines += [
        "",
        "## Files",
        "- `script_en.md` / `script_ms.md`: read these (they are rebuilt from the JSON)",
        "- `script_en.json` / `script_ms.json`: make any wording changes here; stage 2 (voice and video) reads these",
        "",
        "If you edit the JSON files, run `python -m drdoryan_yt check --date " + day + "` again.",
        "",
    ]
    return "\n".join(lines)
