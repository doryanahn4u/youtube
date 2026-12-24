"""Writers that turn candidates into a topic brief and scripts.

ClaudeWriter calls the Claude API. StubWriter needs no key and is used for --dry-run and tests.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Protocol

from .config import Config
from .models import Candidate, Script, Section, TopicBrief
from .variation import VariationPlan

POLICY_RULES = """
Originality rules (YouTube Partner Program, updated July 2026: mass-produced, repetitive or
templated AI content is not monetised):
- Every video must teach something specific. No filler, no generic "AI is changing everything".
- Use the assigned format, hook, local lens and visual style exactly; they differ every day on purpose.
- Use concrete Malaysian / Southeast Asian details (places, institutions, prices in RM, local apps)
  only when they are true or clearly labelled as an illustrative example.
- Never invent statistics, quotes, studies or names. If unsure, say so or leave it out and flag it
  in risk_notes. Every key fact must come from the candidate text or well-established knowledge.
- Leave a clearly marked slot for DrDoryan's own human perspective; a human writes it before upload.
- No medical, legal or financial advice framed as instructions; explain and point to professionals.
- No clickbait that the video does not deliver.
""".strip()


def system_prompt(cfg: Config) -> str:
    b = cfg.brand
    return (
        f"You are the head writer for the faceless YouTube channel {b['name']}.\n"
        f"Channel promise: {b['tagline_en']}\n"
        f"Persona: {b['persona'].strip()}\n"
        f"Audience: {b['audience']}\n\n"
        f"{POLICY_RULES}"
    )


class Writer(Protocol):
    def choose_topic(
        self, candidates: list[Candidate], plan: VariationPlan, recent_topics: list[str], today: date
    ) -> TopicBrief: ...

    def write_script(
        self, brief: TopicBrief, plan: VariationPlan, language: str, reference: Script | None = None
    ) -> Script: ...


class RefusedError(RuntimeError):
    pass


class ClaudeWriter:
    def __init__(self, cfg: Config, client=None):
        import anthropic

        self.cfg = cfg
        self.client = client or anthropic.Anthropic()
        self.system = system_prompt(cfg)

    def _parse(self, prompt: str, schema):
        m = self.cfg.model
        response = self.client.beta.messages.parse(
            model=m["name"],
            max_tokens=int(m.get("max_tokens", 16000)),
            thinking={"type": "adaptive"},
            output_config={"effort": m.get("effort", "high")},
            # If the model declines, the API retries on a suitable fallback model in the same call.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": prompt}],
            output_format=schema,
        )
        if response.stop_reason == "refusal":
            raise RefusedError(f"Claude declined this request: {response.stop_details}")
        if response.stop_reason == "max_tokens":
            raise RuntimeError("Output was cut off at max_tokens; raise [model].max_tokens in config/channel.toml")
        return response.parsed_output

    def choose_topic(self, candidates, plan, recent_topics, today):
        listing = "\n".join(
            f"[{i}] {c.title} | source: {c.source} | {c.published} | {c.url}\n    {c.summary}"
            for i, c in enumerate(candidates)
        )
        recent = "\n".join(f"- {t}" for t in recent_topics) or "- (none yet)"
        prompt = f"""Today is {today.isoformat()}. Choose ONE topic for today's video.

Today's assigned variation (fixed; pick a topic that suits it):
- Format: {plan.format} - {plan.format_brief}
- Local lens: {plan.local_lens}

Topics already covered recently (do not repeat these or near-duplicates):
{recent}

Candidates:
{listing}

Prefer fresh news with a real Southeast Asian angle. Use an evergreen topic-bank candidate only
if no news item fits. Return the brief."""
        return self._parse(prompt, TopicBrief)

    def write_script(self, brief, plan, language, reference=None):
        lo, hi = plan.word_range
        brief_json = brief.model_dump_json(indent=2)
        if language == "en":
            lang_rules = "Write in clear international English that Malaysian viewers find natural. Avoid US-only idioms."
            ref = ""
        else:
            lang_rules = (
                "Write in Bahasa Melayu (standard Malaysian usage, DBP spelling), conversational but correct. "
                "This is a localised version, not a word-for-word translation: adapt examples, idioms and "
                "the hook so they land for Malaysian viewers. Keep technical terms in English where Malaysians "
                "normally do (e.g. 'chatbot', 'AI'), with a short Malay explanation the first time."
            )
            ref = (
                "\nEnglish version for reference (same facts and sources; do not translate literally):\n"
                + (reference.model_dump_json(indent=2) if reference else "(none)")
            )
        prompt = f"""Write today's {'English' if language == 'en' else 'Malay'} script. language field = "{language}".

Topic brief:
{brief_json}

Variation plan (follow exactly):
- Format: {plan.format} - {plan.format_brief}
- Hook: {plan.hook} - {plan.hook_brief}
- Visual style for the 'visual' fields: {plan.visual_style}
- Local lens: {plan.local_lens}
- Narration length (hook + all section narration): {lo}-{hi} words

{lang_rules}
Put the DrDoryan perspective slot where a personal expert view adds the most, and write it as
"[DRDORYAN TAKE: ...one-line prompt for the human reviewer...]".
List sources at the end of the description.{ref}"""
        return self._parse(prompt, Script)


class StubWriter:
    """Offline writer for --dry-run and tests. Output is a placeholder, never for upload."""

    def choose_topic(self, candidates, plan, recent_topics, today):
        c = candidates[0]
        return TopicBrief(
            chosen_candidate_index=0,
            working_title=c.title,
            angle=f"[DRY RUN] {plan.format} for {plan.local_lens}",
            why_now="[DRY RUN] placeholder",
            sea_relevance="[DRY RUN] placeholder",
            key_facts=["[DRY RUN] fact to verify"],
            sources=[c.url or c.source],
            risk_notes="Dry run: not real content.",
        )

    def write_script(self, brief, plan, language, reference=None):
        lo, _ = plan.word_range
        filler = ("demo " if language == "en" else "contoh ") * (lo // 4)
        sections = [
            Section(heading=f"Part {i + 1}", narration=filler.strip(), visual=plan.visual_style)
            for i in range(4)
        ]
        return Script(
            language=language,
            title_options=[f"[DRY RUN] {brief.working_title}"[:70]] * 3,
            thumbnail_text="DRY RUN",
            hook=f"[DRY RUN] {plan.hook_brief}",
            sections=sections,
            drdoryan_take_slot="[DRDORYAN TAKE: write your own view here]",
            call_to_action="Subscribe to DrDoryan." if language == "en" else "Langgan DrDoryan.",
            description="[DRY RUN]\n\nSources:\n" + "\n".join(brief.sources),
            tags=["AI", "DrDoryan", "Malaysia"],
            shorts_cut="[DRY RUN] shorts narration",
        )


def dump(model) -> str:
    return json.dumps(model.model_dump(), ensure_ascii=False, indent=2)
