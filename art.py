"""Artwork lookup for the statistics screens.

Tracks and albums come from the public iTunes Search API; artist photos come
from Deezer, which returns real pictures without an API key and also covers
many small releases iTunes misses. Results are cached in memory and on disk.
Successful lookups live for a month, genuine misses for an hour, and transient
network failures are not cached so they can recover.
"""

from __future__ import annotations

import difflib
import json
import os
import threading
import time
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Any

import netguard

CACHE_TTL_SECONDS = 30 * 24 * 3600
MISS_TTL_SECONDS = 3600
CACHE_MAX = 1500
LOOKUP_TIMEOUT = 8.0
MIN_SCORE = 0.45
MAX_PARALLEL_FETCHES = 4

LOCK = threading.Lock()
FETCH_SEMAPHORE = threading.BoundedSemaphore(MAX_PARALLEL_FETCHES)
MEMORY: dict[str, tuple[float, str]] = {}

ENTITIES = {
    "track": "song",
    "album": "album",
    "artist": "album",  # iTunes fallback for artist artwork
}


def _cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".cache"
    return root / "spotatui-visualizer" / "art.json"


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


def _ttl(value: str | None) -> float:
    return CACHE_TTL_SECONDS if value else MISS_TTL_SECONDS


def _fresh(entry: Any, now: float) -> tuple[bool, str | None]:
    """Return (is_usable, value) for a `[timestamp, url|None]` cache entry."""
    if not isinstance(entry, list) or len(entry) != 2:
        return False, None
    stamp = entry[0]
    if not isinstance(stamp, (int, float)):
        return False, None
    value = entry[1] if isinstance(entry[1], str) else None
    if now - stamp >= _ttl(value):
        return False, None
    return True, value


def normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.lower().split())


def _score(left: str, right: str) -> float:
    return difflib.SequenceMatcher(None, normalize(left), normalize(right)).ratio()


def _upscale(url: str) -> str:
    return url.replace("/100x100bb", "/600x600bb").replace("/100x100bb.", "/600x600bb.")


def _fetch_json(url: str, max_bytes: int) -> dict[str, Any] | None:
    """GET a JSON object, retrying once. None means the network failed."""
    for attempt in range(2):
        with FETCH_SEMAPHORE:
            fetched = netguard.fetch(url, timeout=LOOKUP_TIMEOUT, max_bytes=max_bytes)
        if fetched is not None:
            body, _content_type = fetched
            try:
                payload = json.loads(body)
            except ValueError:
                return None
            return payload if isinstance(payload, dict) else None
        if attempt == 0:
            time.sleep(0.2)
    return None


def _deezer_art(kind: str, name: str, artist: str = "") -> tuple[bool, str | None]:
    """Return (request_ok, image_url) from Deezer for artist/track/album."""
    if kind == "artist":
        endpoint = "artist"
        query = urllib.parse.urlencode({"q": name, "limit": 5})
    else:
        endpoint = kind
        query = urllib.parse.urlencode(
            {"q": f"{artist} {name}".strip(), "limit": 8}
        )
    payload = _fetch_json(
        f"https://api.deezer.com/search/{endpoint}?" + query, 1024 * 1024
    )
    if payload is None:
        return False, None
    best: tuple[float, str] | None = None
    for item in payload.get("data", []):
        if not isinstance(item, dict):
            continue
        if kind == "artist":
            picture = (
                item.get("picture_xl")
                or item.get("picture_big")
                or item.get("picture_medium")
            )
            title = str(item.get("name", ""))
            score = _score(name, title)
            threshold = 0.4
        else:
            album = item.get("album") if isinstance(item.get("album"), dict) else {}
            picture = album.get("cover_xl") if kind == "track" else item.get("cover_xl")
            title = str(item.get("title", ""))
            performer = (
                item.get("artist", {}).get("name", "")
                if isinstance(item.get("artist"), dict)
                else ""
            )
            score = _score(name, title) * 0.7 + _score(artist, performer) * 0.3
            threshold = 0.55
        if not isinstance(picture, str) or not picture.startswith("https://"):
            continue
        if best is None or score > best[0]:
            best = (score, picture)
    if best is None or best[0] < threshold:
        return True, None
    return True, best[1]


def _itunes_results(term: str, entity: str) -> list[dict[str, Any]] | None:
    url = (
        "https://itunes.apple.com/search?"
        + urllib.parse.urlencode(
            {"term": term, "entity": entity, "limit": 8, "country": "US"}
        )
    )
    payload = _fetch_json(url, 2 * 1024 * 1024)
    if payload is None:
        return None
    results = payload.get("results")
    return results if isinstance(results, list) else []


def _pick(kind: str, name: str, artist: str, results: list[dict[str, Any]]) -> str | None:
    best: tuple[float, str] | None = None
    for item in results:
        if not isinstance(item, dict):
            continue
        artwork = item.get("artworkUrl100") or item.get("artworkUrl60")
        if not isinstance(artwork, str):
            continue
        if kind == "artist":
            score = 1.0
        elif kind == "album":
            score = _score(name, str(item.get("collectionName", ""))) * 0.8
            score += _score(artist, str(item.get("artistName", ""))) * 0.2
        else:
            score = _score(name, str(item.get("trackName", ""))) * 0.7
            score += _score(artist, str(item.get("artistName", ""))) * 0.3
        if best is None or score > best[0]:
            best = (score, artwork)
    if best is None:
        return None
    if kind != "artist" and best[0] < MIN_SCORE:
        return None
    return _upscale(best[1])


def lookup(kind: str, name: str, artist: str = "") -> str | None:
    """Return a public 600×600 artwork URL, or None."""
    kind = kind if kind in ENTITIES else "track"
    name = (name or "").strip()
    artist = (artist or "").strip()
    if not name:
        return None
    key = f"{kind}|{normalize(name)}|{normalize(artist)}"
    now = time.time()

    with LOCK:
        cached = MEMORY.get(key)
        if cached and now - cached[0] < _ttl(cached[1] or None):
            return cached[1] or None

    with LOCK:
        fresh, cached_value = _fresh(_load().get(key), now)
    if fresh:
        with LOCK:
            MEMORY[key] = (now, cached_value or "")
        return cached_value

    value: str | None = None
    network_ok = True
    if kind == "artist":
        network_ok, value = _deezer_art("artist", name or artist)
    if value is None:
        term = f"{artist} {name}".strip() if kind != "artist" else artist or name
        results = _itunes_results(term, ENTITIES[kind])
        if results is None:
            network_ok = False
        else:
            value = _pick(kind, name, artist, results)
    if value is None and kind != "artist":
        # iTunes misses a lot of small/indie releases; Deezer usually has them.
        deezer_ok, value = _deezer_art(kind, name, artist)
        network_ok = network_ok or deezer_ok

    if value is None and not network_ok:
        # A timeout or DNS hiccup must not look like "no artwork exists".
        return None

    with LOCK:
        MEMORY[key] = (now, value or "")
        disk = _load()
        disk[key] = [now, value]
        if len(disk) > CACHE_MAX:
            oldest = sorted(
                disk.items(),
                key=lambda item: item[1][0] if isinstance(item[1], list) else 0,
            )
            for stale, _ in oldest[: len(disk) - CACHE_MAX]:
                disk.pop(stale, None)
        _save(disk)
    return value
