"""Collects topic candidates: recent AI news from RSS feeds, plus the evergreen topic bank."""

from __future__ import annotations

import html
import re
import urllib.request
import xml.etree.ElementTree as ET

from .config import Config
from .models import Candidate

_TAG = re.compile(r"<[^>]+>")
_ATOM = "{http://www.w3.org/2005/Atom}"


def _clean(text: str | None) -> str:
    return html.unescape(_TAG.sub(" ", text or "")).strip()[:400]


def parse_feed(xml_bytes: bytes, source: str, limit: int) -> list[Candidate]:
    """Parses RSS 2.0 or Atom into candidates. Bad XML gives an empty list."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return []
    out: list[Candidate] = []
    for item in root.iter("item"):
        title = _clean(item.findtext("title"))
        if title:
            out.append(
                Candidate(
                    title=title,
                    source=source,
                    url=(item.findtext("link") or "").strip(),
                    published=(item.findtext("pubDate") or "").strip(),
                    summary=_clean(item.findtext("description")),
                )
            )
        if len(out) >= limit:
            return out
    for entry in root.iter(f"{_ATOM}entry"):
        title = _clean(entry.findtext(f"{_ATOM}title"))
        link = entry.find(f"{_ATOM}link")
        if title:
            out.append(
                Candidate(
                    title=title,
                    source=source,
                    url=link.get("href", "") if link is not None else "",
                    published=(entry.findtext(f"{_ATOM}updated") or "").strip(),
                    summary=_clean(entry.findtext(f"{_ATOM}summary")),
                )
            )
        if len(out) >= limit:
            break
    return out


def fetch_news(cfg: Config, timeout: float = 15.0) -> list[Candidate]:
    limit = int(cfg.sources.get("max_items_per_feed", 10))
    out: list[Candidate] = []
    for url in cfg.sources.get("feeds", []):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "drdoryan-yt/0.1 (rss reader)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
        except Exception as exc:  # network failures must not stop the day's run
            print(f"[sources] skipped {url}: {exc}")
            continue
        host = urllib.request.urlparse(url).netloc
        out.extend(parse_feed(data, host, limit))
    return out


def bank_candidates(cfg: Config) -> list[Candidate]:
    return [
        Candidate(title=t["title"], source=f"topic_bank:{t.get('region', 'GLOBAL')}")
        for t in cfg.topic_bank
        if t.get("title")
    ]


def collect_candidates(cfg: Config, offline: bool = False) -> list[Candidate]:
    news = [] if offline else fetch_news(cfg)
    seen: set[str] = set()
    out: list[Candidate] = []
    for c in news + bank_candidates(cfg):
        key = c.title.lower()
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out
