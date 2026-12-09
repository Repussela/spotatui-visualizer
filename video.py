"""YouTube lyric-video lookup for Flow mode.

Flow mode draws a muted YouTube embed as ambient background. This module only
reads the public search results page for a video id: it never downloads the
video and the page never plays audio. Results are cached on disk so the same
track is not searched twice.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Any

import netguard

CACHE_TTL_SECONDS = 30 * 24 * 3600
MISS_TTL_SECONDS = 24 * 3600
CACHE_MAX = 500
LOOKUP_TIMEOUT = 10.0
MAX_TEXT = 160
VIDEO_ID = re.compile(r'"videoRenderer":\{"videoId":"([A-Za-z0-9_-]{11})"')
TITLE = re.compile(r'"title":\{"runs":\[\{"text":"([^"]{1,160})"')

LOCK = threading.Lock()
MEMORY: dict[str, tuple[float, dict[str, Any] | None]] = {}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
    ),
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.7",
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
}


def _cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".cache"
    return root / "spotatui-visualizer" / "videos.json"


def _load() -> dict[str, Any]:
    try:
        data = json.loads(_cache_path().read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(entries: dict[str, Any]) -> None:
    try:
        path = _cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(entries, ensure_ascii=False), "utf-8")
        temp.replace(path)
    except OSError:
        pass


def normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.casefold().split())


def _cache_key(artist: str, title: str) -> str:
    return normalize(f"{artist}|{title}")


def _query(artist: str, title: str) -> str:
    parts = [part.strip() for part in (artist, title) if part and part.strip()]
    if not parts:
        return ""
    return " ".join(parts)[:2 * MAX_TEXT] + " lyrics"


def _embed(video_id: str) -> str:
    return (
        "https://www.youtube-nocookie.com/embed/"
        + urllib.parse.quote(video_id, safe="")
        + "?autoplay=1&mute=1&controls=0&modestbranding=1&rel=0"
        + "&loop=1&playlist="
        + urllib.parse.quote(video_id, safe="")
        + "&playsinline=1"
    )


def _candidate(video_id: str, title: str = "") -> dict[str, Any]:
    return {
        "id": video_id,
        "title": title,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "embed_url": _embed(video_id),
        "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
    }


def _search(query: str) -> dict[str, Any] | None:
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
    fetched = netguard.fetch(
        url, timeout=LOOKUP_TIMEOUT, max_bytes=5 * 1024 * 1024, headers=HEADERS
    )
    if fetched is None:
        return None
    body, _content_type = fetched
    text = body.decode("utf-8", "replace")
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    for match in VIDEO_ID.finditer(text):
        video_id = match.group(1)
        if video_id in seen:
            continue
        seen.add(video_id)
        title_match = TITLE.search(text[match.start() : match.start() + 4000])
        candidates.append(
            _candidate(video_id, title_match.group(1) if title_match else "")
        )
        if len(candidates) >= 6:
            break
    if not candidates:
        return None
    primary = dict(candidates[0])
    primary["query"] = query
    primary["candidates"] = candidates
    return primary


def lookup(artist: str, title: str) -> dict[str, Any] | None:
    """Return the first search result for ``artist title lyrics``.

    Empty input, blocked requests and pages without a video id all return
    ``None``; the caller then keeps the Flow layout without a video.
    """
    artist = (artist or "").strip()[:MAX_TEXT]
    title = (title or "").strip()[:MAX_TEXT]
    query = _query(artist, title)
    if not query:
        return None
    key = _cache_key(artist, title)
    now = time.time()

    with LOCK:
        cached = MEMORY.get(key)
        if cached:
            value = cached[1]
            fresh = isinstance(value, dict) and isinstance(value.get("candidates"), list)
            if fresh and now - cached[0] < (CACHE_TTL_SECONDS if value else MISS_TTL_SECONDS):
                return value

        disk = _load()
        entry = disk.get(key)
    if isinstance(entry, list) and len(entry) == 2 and isinstance(entry[0], (int, float)):
        value = entry[1] if isinstance(entry[1], dict) else None
        stale_schema = value is not None and not isinstance(value.get("candidates"), list)
        if stale_schema:
            value = None
        ttl = CACHE_TTL_SECONDS if value else MISS_TTL_SECONDS
        if not stale_schema and now - entry[0] < ttl:
            with LOCK:
                MEMORY[key] = (now, value)
            return value

    found = _search(query)

    with LOCK:
        MEMORY[key] = (now, found)
        disk = _load()
        disk[key] = [now, found]
        if len(disk) > CACHE_MAX:
            oldest = sorted(
                disk.items(),
                key=lambda item: item[1][0] if isinstance(item[1], list) else 0,
            )
            for stale, _ in oldest[: len(disk) - CACHE_MAX]:
                disk.pop(stale, None)
        _save(disk)
    return found
