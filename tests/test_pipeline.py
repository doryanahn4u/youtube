import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest

from drdoryan_yt.config import load_config
from drdoryan_yt.history import History, similarity
from drdoryan_yt.llm import StubWriter
from drdoryan_yt.models import Script, Section
from drdoryan_yt.pipeline import AlreadyApproved, read_status, run_day
from drdoryan_yt.quality import check_pair, check_script
from drdoryan_yt.review import ReviewError, approve, recheck, reject
from drdoryan_yt.sources import parse_feed
from drdoryan_yt.variation import plan_for

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture
def cfg(tmp_path):
    shutil.copytree(REPO / "config", tmp_path / "config")
    return load_config(tmp_path)


def test_parse_rss_and_atom():
    rss = b"""<rss><channel><item><title>AI in Penang &amp; KL</title><link>http://x</link>
    <description>&lt;b&gt;Hello&lt;/b&gt;</description></item></channel></rss>"""
    atom = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Agents</title>
    <link href="http://y"/></entry></feed>"""
    r = parse_feed(rss, "s", 5)
    assert r[0].title == "AI in Penang & KL" and r[0].summary == "Hello"
    assert parse_feed(atom, "s", 5)[0].url == "http://y"
    assert parse_feed(b"not xml", "s", 5) == []


def test_variation_is_deterministic_and_avoids_recent_format():
    d = date(2026, 12, 21)
    assert plan_for(d, []) == plan_for(d, [])
    first = plan_for(d, [])
    recent = [{"date": "2026-12-20", "variation": {"format": first.format}}]
    assert plan_for(d, recent).format != first.format


def test_formats_vary_over_two_weeks():
    recent, formats = [], []
    day = date(2026, 12, 1)
    for i in range(14):
        p = plan_for(day + timedelta(days=i), recent, 3)
        formats.append(p.format)
        recent.append({"date": (day + timedelta(days=i)).isoformat(), "variation": p.to_dict()})
    for i in range(3, 14):
        assert formats[i] not in formats[i - 3 : i]


def test_similarity():
    assert similarity("AI scams in Malaysia", "Malaysia AI scams rising") > 0.5
    assert similarity("AI scams in Malaysia", "Data centres in Johor") == 0


def test_dry_run_writes_review_folder_and_cannot_be_approved(cfg):
    folder = run_day(cfg, StubWriter(), date(2026, 12, 21), offline=True, dry_run=True)
    for name in ["brief.json", "plan.json", "script_en.json", "script_ms.json", "script_en.md", "script_ms.md", "review.md"]:
        assert (folder / name).exists()
    assert read_status(folder)["status"] == "dry_run"
    assert not cfg.history_file.exists()  # dry runs do not use up topics
    with pytest.raises(ReviewError):
        approve(cfg, "2026-12-21", "x" * 50, "y" * 50, "me")


def _good_script(lang: str, words: int) -> Script:
    word = "the AI tool is useful for you" if lang == "en" else "ini alat yang boleh membantu anda dan kita"
    n = max(1, words // (4 * len(word.split())))
    body = " ".join([word] * n)
    return Script(
        language=lang,
        title_options=["A title", "B title", "C title"],
        thumbnail_text="Big idea",
        hook=f"hook {lang}",
        sections=[Section(heading=f"S{i}", narration=body, visual="v") for i in range(4)],
        drdoryan_take_slot="[DRDORYAN TAKE: your view]",
        call_to_action="cta",
        description="desc\nSources: https://example.com",
        tags=["AI"],
        shorts_cut="short",
    )


class GoodWriter(StubWriter):
    def write_script(self, brief, plan, language, reference=None):
        return _good_script(language, sum(plan.word_range) // 2)


def test_full_review_flow(cfg):
    day = date(2026, 12, 22)
    folder = run_day(cfg, GoodWriter(), day, offline=True)
    status = read_status(folder)
    assert status["status"] == "pending_review" and status["errors"] == []

    # Unticked checklist blocks approval.
    with pytest.raises(ReviewError, match="not ticked"):
        approve(cfg, day.isoformat(), "x" * 50, "y" * 50, "me")
    review = folder / "review.md"
    review.write_text(review.read_text().replace("- [ ] ", "- [x] "))

    # A too-short human perspective blocks approval.
    with pytest.raises(ReviewError, match="at least"):
        approve(cfg, day.isoformat(), "short", "y" * 50, "me")

    take_en = "From my years advising on AI policy, the real risk here is overtrust, not the tool."
    take_ms = "Daripada pengalaman saya, risiko sebenar ialah terlalu percaya, bukan alat itu sendiri."
    approve(cfg, day.isoformat(), take_en, take_ms, "DrDoryan")
    assert read_status(folder)["status"] == "approved"
    assert json.loads((folder / "script_en.json").read_text())["drdoryan_take_slot"] == take_en
    assert take_ms in (folder / "script_ms.md").read_text()
    assert History(cfg.history_file).entries[0]["status"] == "approved"

    with pytest.raises(AlreadyApproved):
        run_day(cfg, GoodWriter(), day, offline=True)


def test_next_day_avoids_same_topic(cfg):
    run_day(cfg, GoodWriter(), date(2026, 12, 22), offline=True)
    first = History(cfg.history_file).entries[0]["topic"]
    folder = run_day(cfg, GoodWriter(), date(2026, 12, 23), offline=True)
    candidates = json.loads((folder / "candidates.json").read_text())
    assert first not in [c["title"] for c in candidates]


def test_quality_catches_problems():
    plan = plan_for(date(2026, 12, 21), [])
    en = _good_script("en", sum(plan.word_range) // 2)
    en.drdoryan_take_slot = "nothing"
    en.hook = "In today's fast-paced world, AI is a game-changer"
    msgs = [str(i) for i in check_script(en, plan)]
    assert any("DRDORYAN TAKE" in m and m.startswith("ERROR") for m in msgs)
    assert any("generic phrase" in m for m in msgs)

    ms_in_english = _good_script("en", sum(plan.word_range) // 2).model_copy(update={"language": "ms"})
    assert any("reads mostly like English" in str(i) for i in check_script(ms_in_english, plan))
    assert any("identical" in str(i) for i in check_pair(en, en.model_copy(update={"language": "ms"})))


def test_recheck_and_reject(cfg):
    day = date(2026, 12, 24)
    folder = run_day(cfg, GoodWriter(), day, offline=True)
    data = json.loads((folder / "script_ms.json").read_text())
    data["hook"] = "hook en"  # now identical to the English hook
    (folder / "script_ms.json").write_text(json.dumps(data))
    assert any("identical" in i for i in recheck(cfg, day.isoformat()))
    assert read_status(folder)["errors"]
    reject(cfg, day.isoformat(), "weak angle")
    assert read_status(folder)["status"] == "rejected"
