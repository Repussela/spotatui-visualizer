"""Related-artist discovery for the Discover screen.

Spotatui's Lua API does not expose Spotify's related artists, so this module
asks Deezer's public API instead. Lookups are cached on disk for a month and
kept off the main `/api/insights` path so a slow network never delays the
statistics that already work offline.
"""

from __future__ import annotations

import json
import os
import threading
import time
import unicodedata
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import netguard

CACHE_TTL_SECONDS = 30 * 24 * 3600
CACHE_MAX = 600
LOOKUP_TIMEOUT = 5.0
MAX_SEEDS = 5
PER_SEED = 5
MAX_RESULTS = 10
MIN_SEED_SCORE = 0.5

LOCK = threading.Lock()
MEMORY: dict[str, tuple[float, list[dict[str, str]]]] = {}


def _cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".cache"
    return root / "spotatui-visualizer" / "related.json"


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
    return " ".join(text.lower().split())


def _score(left: str, right: str) -> float:
    import difflib

    return difflib.SequenceMatcher(None, normalize(left), normalize(right)).ratio()


def _fetch_json(url: str) -> dict[str, Any] | None:
    fetched = netguard.fetch(url, timeout=LOOKUP_TIMEOUT, max_bytes=1024 * 1024)
    if fetched is None:
        return None
    body, _content_type = fetched
    try:
        payload = json.loads(body)
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def _deezer_artist_id(name: str) -> str | None:
    query = urllib.parse.urlencode({"q": name, "limit": 5})
    payload = _fetch_json("https://api.deezer.com/search/artist?" + query)
    if payload is None:
        return None
    best: tuple[float, str] | None = None
    for item in payload.get("data", []):
        if not isinstance(item, dict):
            continue
        artist_id = item.get("id")
        if not isinstance(artist_id, int) or artist_id <= 0:
            continue
        score = _score(name, str(item.get("name", "")))
        if best is None or score > best[0]:
            best = (score, str(artist_id))
    if best is None or best[0] < MIN_SEED_SCORE:
        return None
    return best[1]


def _clean(results: Any) -> list[dict[str, str]]:
    artists: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in results or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        key = normalize(name)
        if not name or key in seen:
            continue
        seen.add(key)
        picture = item.get("picture_xl") or item.get("picture_big")
        artists.append(
            {
                "name": name[:120],
                "image_url": picture if isinstance(picture, str) else "",
            }
        )
        if len(artists) >= PER_SEED:
            break
    return artists


def related_for(artist: str) -> list[dict[str, str]]:
    """Return up to PER_SEED related artists, cached for a month."""
    artist = (artist or "").strip()
    if not artist:
        return []
    key = normalize(artist)
    now = time.time()

    with LOCK:
        cached = MEMORY.get(key)
        if cached and now - cached[0] < CACHE_TTL_SECONDS:
            return cached[1]

    with LOCK:
        disk = _load()
        entry = disk.get(key)
    if isinstance(entry, list) and len(entry) == 2 and isinstance(entry[0], (int, float)):
        if now - entry[0] < CACHE_TTL_SECONDS and isinstance(entry[1], list):
            value = _clean(entry[1])
            with LOCK:
                MEMORY[key] = (now, value)
            return value

    artist_id = _deezer_artist_id(artist)
    if not artist_id:
        return []

    payload = _fetch_json(
        f"https://api.deezer.com/artist/{artist_id}/related?limit={PER_SEED}"
    )
    if payload is None:
        return []
    value = _clean(payload.get("data"))

    with LOCK:
        MEMORY[key] = (now, value)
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


def for_artists(seeds: list[str], max_seeds: int = MAX_SEEDS) -> list[dict[str, str]]:
    """Merge related artists for several seeds, interleaved and deduplicated."""
    clean_seeds: list[str] = []
    seen_seeds: set[str] = set()
    for seed in seeds:
        text = str(seed or "").strip()
        key = normalize(text)
        if not text or key in seen_seeds:
            continue
        seen_seeds.add(key)
        clean_seeds.append(text)
        if len(clean_seeds) >= max_seeds:
            break
    if not clean_seeds:
        return []

    with ThreadPoolExecutor(max_workers=len(clean_seeds)) as pool:
        groups = list(pool.map(related_for, clean_seeds))

    merged: list[dict[str, str]] = []
    seen: set[str] = set()
    for index in range(PER_SEED):
        for seed, group in zip(clean_seeds, groups):
            if index >= len(group):
                continue
            item = group[index]
            key = normalize(item["name"])
            if key in seen:
                continue
            seen.add(key)
            merged.append(
                {
                    "name": item["name"],
                    "image_url": item.get("image_url", ""),
                    "seed": seed,
                }
            )
            if len(merged) >= MAX_RESULTS:
                return merged
    return merged
