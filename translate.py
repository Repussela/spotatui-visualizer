"""User-initiated lyric translation.

The translation button sends the current lyric lines to Google's public
translation endpoint (the unofficial `translate_a/single` endpoint, same as the
browser widget). It is never automatic. Line order is preserved by translating
batches joined with newlines and falling back to one request per line if the
provider changes the number of lines.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

import netguard

ALLOWED_TARGETS = {
    "es": "Español",
    "en": "English",
    "fr": "Français",
    "de": "Deutsch",
    "it": "Italiano",
    "pt": "Português",
    "ja": "日本語",
    "ko": "한국어",
    "ru": "Русский",
    "zh": "中文",
}
MAX_LINES = 600
MAX_LINE_CHARS = 500
BATCH_LINES = 20
TIMEOUT = 10.0

LOCK = threading.Lock()
MEMORY: dict[tuple[str, str], str] = {}
CACHE_TTL_SECONDS = 180 * 24 * 3600
CACHE_MAX = 5000


def _cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".cache"
    return root / "spotatui-visualizer" / "translations.json"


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


def _key(text: str, target: str) -> str:
    return hashlib.sha256(f"{target}\0{text}".encode("utf-8")).hexdigest()


def _fetch(text: str, target: str, mode: str = "t") -> str | None:
    params = {"client": "gtx", "sl": "auto", "tl": target, "q": text}
    if mode == "rm":
        params["dt"] = "rm"
    else:
        params["dt"] = "t"
    query = urllib.parse.urlencode(params)
    fetched = netguard.fetch(
        "https://translate.googleapis.com/translate_a/single?" + query,
        timeout=TIMEOUT,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
            )
        },
        max_bytes=2 * 1024 * 1024,
    )
    if fetched is None:
        return None
    try:
        payload = json.loads(fetched[0])
        segments = payload[0]
    except (ValueError, IndexError, TypeError):
        return None
    parts: list[str] = []
    for segment in segments if isinstance(segments, list) else []:
        if not isinstance(segment, list):
            continue
        value = None
        if mode == "rm" and len(segment) > 3 and isinstance(segment[3], str):
            value = segment[3]
        elif segment and isinstance(segment[0], str):
            value = segment[0]
        if value:
            parts.append(value)
    result = html.unescape("".join(parts)).strip()
    return result or None


def _cached(text: str, target: str) -> str | None:
    with LOCK:
        value = MEMORY.get((target, text))
        if value is not None:
            return value
        disk = _load()
        entry = disk.get(_key(text, target))
        if (
            isinstance(entry, list)
            and len(entry) == 2
            and isinstance(entry[0], (int, float))
            and time.time() - entry[0] < CACHE_TTL_SECONDS
            and isinstance(entry[1], str)
        ):
            MEMORY[(target, text)] = entry[1]
            return entry[1]
    return None


def _remember(text: str, target: str, value: str) -> None:
    with LOCK:
        if len(MEMORY) > 3000:
            for key in list(MEMORY)[:500]:
                MEMORY.pop(key, None)
        MEMORY[(target, text)] = value
        disk = _load()
        disk[_key(text, target)] = [time.time(), value]
        if len(disk) > CACHE_MAX:
            oldest = sorted(
                disk.items(),
                key=lambda item: item[1][0] if isinstance(item[1], list) else 0,
            )
            for stale, _ in oldest[: len(disk) - CACHE_MAX]:
                disk.pop(stale, None)
        _save(disk)


def _translate_batch(texts: list[str], target: str) -> list[str] | None:
    missing: list[int] = []
    values: list[str | None] = [None] * len(texts)
    for index, text in enumerate(texts):
        cached = _cached(text, target)
        if cached is not None:
            values[index] = cached
        else:
            missing.append(index)
    if not missing:
        return [value or "" for value in values]

    joined = "\n".join(texts[index] for index in missing)
    translated = _fetch(joined, target, "t")
    if translated is None:
        return None
    parts = translated.split("\n")
    while parts and parts[-1] == "":
        parts.pop()
    if len(parts) != len(missing):
        # The provider changed line boundaries. Translate one line at a time so
        # the timing of every original line is preserved.
        parts = []
        for index in missing:
            one = _fetch(texts[index], target, "t")
            if one is None:
                return None
            parts.append(one.replace("\n", " ").strip())
    for index, value in zip(missing, parts):
        cleaned = value.strip()
        if not cleaned:
            return None
        values[index] = cleaned
        _remember(texts[index], target, cleaned)
    return [value or "" for value in values]


def romanize_lines(lines: Any) -> list[str] | None:
    """Transliterate lines to Latin script using Google's ``dt=rm`` mode.

    Romanization is requested line by line: the service may collapse several
    lines into one segment, which would destroy the timing mapping.
    """
    if not isinstance(lines, list) or len(lines) == 0 or len(lines) > MAX_LINES:
        return None
    source = []
    for line in lines:
        if not isinstance(line, str):
            return None
        source.append(line[:MAX_LINE_CHARS])
    result = list(source)
    for index, text in enumerate(source):
        stripped = text.strip()
        if (
            not stripped
            or stripped == "♪"
            or (stripped.startswith("[") and stripped.endswith("]"))
        ):
            continue
        cached = _cached(text, "__romaji__")
        if cached is None:
            cached = _fetch(text, "en", "rm")
            if cached is None:
                return None
            cached = cached.replace("\n", " ").strip()
            if not cached:
                return None
            _remember(text, "__romaji__", cached)
        result[index] = cached
    return result


def translate_lines(lines: Any, target: str) -> list[str] | None:
    if target not in ALLOWED_TARGETS or not isinstance(lines, list):
        return None
    if len(lines) == 0 or len(lines) > MAX_LINES:
        return None
    cleaned = []
    for line in lines:
        if not isinstance(line, str):
            return None
        cleaned.append(line[:MAX_LINE_CHARS])
    source = cleaned

    # Keep empty lines and instrumental markers untouched.
    indexes = [
        index
        for index, text in enumerate(source)
        if text.strip()
        and text.strip() != "♪"
        and not (text.strip().startswith("[") and text.strip().endswith("]"))
    ]
    result = list(source)
    for start in range(0, len(indexes), BATCH_LINES):
        batch = indexes[start : start + BATCH_LINES]
        translated = _translate_batch([source[index] for index in batch], target)
        if translated is None or len(translated) != len(batch):
            return None
        for index, value in zip(batch, translated):
            result[index] = value
    return result
