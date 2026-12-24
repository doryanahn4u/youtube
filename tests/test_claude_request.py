"""Checks the exact request ClaudeWriter sends, using a fake HTTP transport (no real API call)."""

import json
import shutil
from datetime import date
from pathlib import Path

import anthropic
import httpx2 as httpx

from drdoryan_yt.config import load_config
from drdoryan_yt.llm import ClaudeWriter
from drdoryan_yt.models import Candidate
from drdoryan_yt.variation import plan_for

REPO = Path(__file__).resolve().parent.parent

BRIEF = {
    "chosen_candidate_index": 0,
    "working_title": "Deepfake scams in Malaysia",
    "angle": "a",
    "why_now": "b",
    "sea_relevance": "c",
    "key_facts": ["d"],
    "sources": ["https://example.com"],
    "risk_notes": "",
}


def test_choose_topic_request_shape(tmp_path):
    shutil.copytree(REPO / "config", tmp_path / "config")
    cfg = load_config(tmp_path)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        seen["beta"] = request.headers.get("anthropic-beta", "")
        return httpx.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-opus-5-5",
                "content": [{"type": "text", "text": json.dumps(BRIEF)}],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 10},
            },
        )

    client = anthropic.Anthropic(api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    writer = ClaudeWriter(cfg, client=client)
    brief = writer.choose_topic(
        [Candidate(title="Deepfake scams", source="x")], plan_for(date(2026, 12, 21), []), [], date(2026, 12, 21)
    )
    assert brief.working_title == "Deepfake scams in Malaysia"
    body = seen["body"]
    assert body["model"] == "claude-opus-5-5"
    assert body["thinking"] == {"type": "adaptive"}
    assert body["output_config"]["effort"] == "high"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in seen["beta"]
    assert "DrDoryan" in body["system"][0]["text"]
