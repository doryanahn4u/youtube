"""Structured shapes the model must return (validated with Pydantic)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Candidate(BaseModel):
    """A raw topic idea from a news feed or the evergreen topic bank."""

    title: str
    source: str
    url: str = ""
    published: str = ""
    summary: str = ""


class TopicBrief(BaseModel):
    """The day's chosen topic, decided by the model from the candidates."""

    chosen_candidate_index: int = Field(description="0-based index into the candidate list")
    working_title: str
    angle: str = Field(description="The specific, non-generic point of view for this video")
    why_now: str = Field(description="Why this matters to Southeast Asian viewers this week")
    sea_relevance: str = Field(description="Concrete Malaysia/SEA connection: people, places, ringgit, local apps")
    key_facts: list[str] = Field(description="Facts the script relies on; each must be checkable")
    sources: list[str] = Field(description="URLs or publication names for the key facts")
    risk_notes: str = Field(description="Claims needing human verification, sensitive angles, or empty")


class Section(BaseModel):
    heading: str
    narration: str = Field(description="Exactly what the AI narrator voice says")
    visual: str = Field(description="What appears on screen: b-roll, chart, text overlay, screen recording")
    on_screen_text: str = ""


class Script(BaseModel):
    language: Literal["en", "ms"]
    title_options: list[str] = Field(description="3 title options, under 70 characters each")
    thumbnail_text: str = Field(description="2 to 5 words for the thumbnail")
    hook: str = Field(description="First 5-10 seconds of narration")
    sections: list[Section]
    drdoryan_take_slot: str = Field(
        description="Placeholder sentence marking where DrDoryan's own human perspective will be inserted"
    )
    call_to_action: str
    description: str = Field(description="YouTube description, with sources listed at the end")
    tags: list[str]
    shorts_cut: str = Field(description="A self-contained 45-55 second Shorts narration taken from this script")
