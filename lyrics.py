"""Lyrics fallbacks for tracks Spotatui could not resolve.

The plugin talks to Spotatui and LRCLIB; this module is the server-side safety
net. It tries public sources in order, caches results on disk and returns a
source tag plus optional timestamps so the page can treat plain and synced
lyrics differently.

Genius is plain text: its public search endpoint works without a token, but the
song page is parsed from HTML. NetEase can return LRC; Lyrics.ovh is plain text;
LRCLIB is the synced source of last resort when the plugin's request missed.
"""

from __future__ import annotations

import html
import json
import os
import re
import threading
import time
import unicodedata
import urllib.parse
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Callable

import netguard

CACHE_TTL_SECONDS = 30 * 24 * 3600
MISS_TTL_SECONDS = 3600
CACHE_MAX = 500
LOOKUP_TIMEOUT = 8.0
MAX_LINES = 600
MIN_SCORE = 0.55

LOCK = threading.Lock()
MEMORY: dict[str, tuple[float, dict[str, Any] | None]] = {}

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
}

PROVIDERS: dict[str, Callable[..., dict[str, Any] | None]] = {}
AUTO_ORDER = ("lrclib", "netease", "genius", "lyrics.ovh")


def _cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".cache"
    return root / "spotatui-visualizer" / "lyrics.json"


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


def _ttl(result: dict[str, Any] | None) -> float:
    return CACHE_TTL_SECONDS if result else MISS_TTL_SECONDS


def normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"[\(\[].*?[\)\]]", " ", text)
    return " ".join(text.lower().split())


def _score(left: str, right: str) -> float:
    return SequenceMatcher(None, normalize(left), normalize(right)).ratio()


def _artist_score(requested: str, candidate: str) -> float:
    wanted = normalize(requested)
    offered = normalize(candidate)
    if not wanted or not offered:
        return 0.0
    if wanted in offered:
        return 1.0
    return _score(wanted, offered)


def _fetch_json(
    url: str, *, headers: dict[str, str] | None = None, max_bytes: int = 3 * 1024 * 1024
) -> Any:
    fetched = netguard.fetch(url, timeout=LOOKUP_TIMEOUT, max_bytes=max_bytes, headers=headers)
    if fetched is None:
        return None
    body, _content_type = fetched
    try:
        return json.loads(body)
    except ValueError:
        return None


def _fetch_text(url: str, *, headers: dict[str, str] | None = None) -> str | None:
    fetched = netguard.fetch(
        url,
        timeout=LOOKUP_TIMEOUT,
        max_bytes=4 * 1024 * 1024,
        headers=headers or BROWSER_HEADERS,
    )
    if fetched is None:
        return None
    body, _content_type = fetched
    try:
        return body.decode("utf-8", errors="replace")
    except (UnicodeDecodeError, AttributeError):
        return None


def _clean_lines(lines: list[str], *, drop_sections: bool = True) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for raw in lines:
        text = " ".join(str(raw).split())
        if not text:
            continue
        if text in {"You might also like", "Embed", "Read More"}:
            continue
        if re.fullmatch(r"\d+", text):
            continue
        if drop_sections and re.fullmatch(r"\[[^\]]+\]", text):
            continue
        text = text[:300]
        result.append({"time_ms": 0, "text": text})
        if len(result) >= MAX_LINES:
            break
    return result


TIMESTAMP_RE = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")


LRC_METADATA_RE = re.compile(
    r"^(作词|作曲|编曲|制作人|Lyrics|Composed|Written|Producer)\s*[:：]",
    re.I,
)


def parse_lrc(text: str) -> list[dict[str, Any]]:
    """Return timed lines from LRC, including multiple tags on one line."""
    lines: list[dict[str, Any]] = []
    for raw in (text or "").splitlines():
        stamps = list(TIMESTAMP_RE.finditer(raw))
        if not stamps:
            continue
        body = TIMESTAMP_RE.sub("", raw).strip()
        if not body or LRC_METADATA_RE.match(body):
            continue
        for stamp in stamps:
            minutes = int(stamp.group(1))
            seconds = int(stamp.group(2))
            fraction = stamp.group(3) or ""
            millis = int(fraction.ljust(3, "0")[:3]) if fraction else 0
            lines.append(
                {
                    "time_ms": (minutes * 60 + seconds) * 1000 + millis,
                    "text": body[:300],
                }
            )
    lines.sort(key=lambda item: item["time_ms"])
    cleaned: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()
    for line in lines:
        key = (line["time_ms"], line["text"])
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(line)
        if len(cleaned) >= MAX_LINES:
            break
    return cleaned


def _result(
    source: str,
    lines: list[dict[str, Any]],
    *,
    synced: bool,
    url: str = "",
) -> dict[str, Any] | None:
    if not lines:
        return None
    timed = [line for line in lines if int(line.get("time_ms") or 0) > 0]
    if not synced or len(timed) < 2:
        synced = False
    return {
        "source": source,
        "url": url,
        "synced": synced,
        "lines": [
            {
                "time_ms": int(line.get("time_ms") or 0) if synced else 0,
                "text": str(line.get("text") or "")[:300],
            }
            for line in lines
            if str(line.get("text") or "").strip()
        ][:MAX_LINES],
    }


def _genius(
    artist: str, title: str, album: str, duration_ms: int, match: int = 0
) -> dict[str, Any] | None:
    query = urllib.parse.urlencode({"q": f"{artist} {title}".strip()})
    payload = _fetch_json("https://genius.com/api/search/multi?" + query)
    if not isinstance(payload, dict):
        return None
    candidates: list[tuple[float, dict[str, Any]]] = []
    seen: set[str] = set()
    for section in payload.get("response", {}).get("sections", []):
        if not isinstance(section, dict):
            continue
        for hit in section.get("hits", []):
            result = hit.get("result") if isinstance(hit, dict) else None
            if not isinstance(result, dict) or result.get("instrumental"):
                continue
            if result.get("_type") not in (None, "song"):
                continue
            path = result.get("path")
            if not isinstance(path, str) or not path.startswith("/") or path in seen:
                continue
            seen.add(path)
            name = str(result.get("title") or result.get("full_title") or "")
            artists = str(result.get("artist_names") or result.get("primary_artist_names") or "")
            score = _score(title, name) * 0.72 + _artist_score(artist, artists) * 0.28
            if result.get("lyrics_state") == "complete":
                score += 0.03
            candidates.append((score, result))
    if not candidates:
        return None
    candidates = [item for item in candidates if item[0] >= MIN_SCORE]
    candidates.sort(key=lambda item: item[0], reverse=True)
    if not candidates:
        return None
    index = min(max(0, int(match)), len(candidates) - 1)
    _score_value, best = candidates[index]
    path = str(best.get("path") or "")
    page = _fetch_text("https://genius.com" + path)
    if not page:
        return None
    lines = _genius_lines(page)
    result = _result(
        "genius",
        lines,
        synced=False,
        url=str(best.get("url") or ("https://genius.com" + path)),
    )
    if result:
        result["match"] = index
        result["matches"] = [
            {
                "title": str(item.get("title") or item.get("full_title") or ""),
                "artists": str(item.get("artist_names") or item.get("primary_artist_names") or ""),
                "url": str(item.get("url") or ""),
            }
            for _score_value, item in candidates[:5]
        ]
    return result


CONTAINER_RE = re.compile(r'<div[^>]*\bdata-lyrics-container="true"[^>]*>', re.I)
DIV_RE = re.compile(r"</?div\b[^>]*>", re.I)
SCRIPT_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.I | re.S)
BR_RE = re.compile(r"<br\s*/?>", re.I)
BLOCK_END_RE = re.compile(r"</(?:p|div|li|h[1-6])\s*>", re.I)


def _genius_blocks(page: str) -> list[str]:
    blocks: list[str] = []
    for opening in CONTAINER_RE.finditer(page):
        start = opening.end()
        depth = 1
        for tag in DIV_RE.finditer(page, start):
            if tag.group(0).startswith("</"):
                depth -= 1
            else:
                depth += 1
            if depth == 0:
                blocks.append(page[start : tag.start()])
                break
    return blocks


def _genius_lines(page: str) -> list[dict[str, Any]]:
    lines: list[str] = []
    for block in _genius_blocks(page):
        block = SCRIPT_RE.sub(" ", block)
        block = BR_RE.sub("\n", block)
        block = BLOCK_END_RE.sub("\n", block)
        block = re.sub(r"<[^>]+>", "", block)
        block = re.sub(r"&nbsp;?", " ", block)
        block = html.unescape(block)
        for raw in block.splitlines():
            text = " ".join(raw.split())
            if not text:
                continue
            if re.fullmatch(r"\[[^\]]+\]", text):
                continue
            if re.fullmatch(r"\d+\s+Contributors?", text):
                continue
            if len(lines) < 3 and text.endswith(" Lyrics"):
                continue
            if text in {"You might also like", "Embed", "Translations"}:
                continue
            lines.append(text)
            if len(lines) >= MAX_LINES:
                break
    return [{"time_ms": 0, "text": text} for text in lines]


def _netease(
    artist: str, title: str, album: str, duration_ms: int, match: int = 0
) -> dict[str, Any] | None:
    query = urllib.parse.urlencode(
        {"s": f"{artist} {title}".strip(), "type": 1, "limit": 5}
    )
    headers = {**BROWSER_HEADERS, "Referer": "https://music.163.com/"}
    payload = _fetch_json("https://music.163.com/api/search/get?" + query, headers=headers)
    if not isinstance(payload, dict):
        return None
    songs = payload.get("result", {}).get("songs", [])
    if not isinstance(songs, list):
        return None
    best: tuple[float, dict[str, Any]] | None = None
    for song in songs:
        if not isinstance(song, dict):
            continue
        artists = song.get("artists") or []
        names = ", ".join(
            str(item.get("name") or "")
            for item in artists
            if isinstance(item, dict)
        )
        score = _score(title, str(song.get("name") or "")) * 0.72
        score += _artist_score(artist, names) * 0.28
        if best is None or score > best[0]:
            best = (score, song)
    if best is None or best[0] < MIN_SCORE:
        return None
    candidates = sorted(
        (
            (score, song)
            for score, song in (
                (
                    _score(title, str(song.get("name") or "")) * 0.72
                    + _artist_score(
                        artist,
                        ", ".join(
                            str(item.get("name") or "")
                            for item in (song.get("artists") or [])
                            if isinstance(item, dict)
                        ),
                    )
                    * 0.28,
                    song,
                )
                for song in songs
                if isinstance(song, dict)
            )
            if score >= MIN_SCORE
        ),
        key=lambda item: item[0],
        reverse=True,
    )
    if not candidates:
        return None
    index = min(max(0, int(match)), len(candidates) - 1)
    song_id = candidates[index][1].get("id")
    if not isinstance(song_id, int):
        return None
    lyric_payload = _fetch_json(
        f"https://music.163.com/api/song/lyric?id={song_id}&lv=1&kv=1&tv=-1",
        headers=headers,
    )
    if not isinstance(lyric_payload, dict):
        return None
    text = ""
    lrc = lyric_payload.get("lrc")
    if isinstance(lrc, dict):
        text = str(lrc.get("lyric") or "")
    lines = parse_lrc(text)
    if not lines:
        return None
    result = _result(
        "netease",
        lines,
        synced=True,
        url=f"https://music.163.com/song?id={song_id}",
    )
    if result:
        result["match"] = index
        result["matches"] = [
            {
                "title": str(item.get("name") or ""),
                "artists": ", ".join(
                    str(artist_item.get("name") or "")
                    for artist_item in (item.get("artists") or [])
                    if isinstance(artist_item, dict)
                ),
                "url": f"https://music.163.com/song?id={item.get('id')}",
            }
            for _score_value, item in candidates[:5]
        ]
    return result


def _lyrics_ovh(
    artist: str, title: str, album: str, duration_ms: int, match: int = 0
) -> dict[str, Any] | None:
    url = (
        "https://api.lyrics.ovh/v1/"
        + urllib.parse.quote(artist, safe="")
        + "/"
        + urllib.parse.quote(title, safe="")
    )
    payload = _fetch_json(url)
    if not isinstance(payload, dict):
        return None
    text = str(payload.get("lyrics") or "")
    if not text.strip():
        return None
    lines = _clean_lines(text.splitlines())
    return _result("lyrics.ovh", lines, synced=False, url=url)


def _lrclib(
    artist: str, title: str, album: str, duration_ms: int, match: int = 0
) -> dict[str, Any] | None:
    params = {"artist_name": artist, "track_name": title}
    if album:
        params["album_name"] = album
    payload = _fetch_json("https://lrclib.net/api/search?" + urllib.parse.urlencode(params))
    if not isinstance(payload, list):
        return None
    best: tuple[float, dict[str, Any]] | None = None
    for item in payload:
        if not isinstance(item, dict) or item.get("instrumental"):
            continue
        score = _score(title, str(item.get("trackName") or "")) * 0.7
        score += _artist_score(artist, str(item.get("artistName") or "")) * 0.3
        try:
            item_duration = int(item.get("duration") or 0) * 1000
        except (TypeError, ValueError):
            item_duration = 0
        if duration_ms and item_duration:
            delta = abs(item_duration - duration_ms)
            if delta <= 5000:
                score += 0.06
            elif delta > 45000:
                score -= 0.08
        if best is None or score > best[0]:
            best = (score, item)
    if best is None or best[0] < MIN_SCORE:
        return None
    candidates = sorted(
        (
            (
                _score(title, str(candidate.get("trackName") or "")) * 0.7
                + _artist_score(artist, str(candidate.get("artistName") or "")) * 0.3,
                candidate,
            )
            for candidate in payload
            if isinstance(candidate, dict) and not candidate.get("instrumental")
        ),
        key=lambda item: item[0],
        reverse=True,
    )
    candidates = [item for item in candidates if item[0] >= MIN_SCORE]
    if not candidates:
        return None
    index = min(max(0, int(match)), len(candidates) - 1)
    item = candidates[index][1]
    url = f"https://lrclib.net/api/get/{item.get('id')}" if item.get("id") else ""
    matches = [
        {
            "title": str(candidate.get("trackName") or ""),
            "artists": str(candidate.get("artistName") or ""),
            "url": f"https://lrclib.net/api/get/{candidate.get('id')}"
            if candidate.get("id")
            else "",
        }
        for _score_value, candidate in candidates[:5]
    ]
    synced_text = str(item.get("syncedLyrics") or "")
    lines = parse_lrc(synced_text)
    result = None
    if lines:
        result = _result("lrclib", lines, synced=True, url=url)
    else:
        plain = str(item.get("plainLyrics") or "")
        if plain:
            result = _result(
                "lrclib", _clean_lines(plain.splitlines()), synced=False, url=url
            )
    if result:
        result["match"] = index
        result["matches"] = matches
    return result


PROVIDERS.update(
    {
        "genius": _genius,
        "netease": _netease,
        "lyrics.ovh": _lyrics_ovh,
        "lrclib": _lrclib,
    }
)


def _cache_key(artist: str, title: str, album: str, source: str, match: int) -> str:
    return "|".join(
        [source, normalize(artist), normalize(title), normalize(album), str(match)]
    )


def resolve(
    artist: str,
    title: str,
    album: str = "",
    duration_ms: int = 0,
    source: str = "auto",
    match: int = 0,
) -> dict[str, Any] | None:
    """Find lyrics, trying providers in order. Results and misses are cached."""
    artist = (artist or "").strip()[:200]
    title = (title or "").strip()[:200]
    album = (album or "").strip()[:200]
    if not artist or not title:
        return None
    source = source if source in PROVIDERS else "auto"
    match = max(0, min(20, int(match or 0)))
    key = _cache_key(artist, title, album, source, match)
    now = time.time()

    with LOCK:
        cached = MEMORY.get(key)
        if cached and now - cached[0] < _ttl(cached[1]):
            return cached[1]

    with LOCK:
        disk = _load()
        entry = disk.get(key)
    if isinstance(entry, list) and len(entry) == 2 and isinstance(entry[0], (int, float)):
        value = entry[1] if isinstance(entry[1], dict) else None
        if now - entry[0] < _ttl(value):
            with LOCK:
                MEMORY[key] = (now, value)
            return value

    order = (source,) if source != "auto" else AUTO_ORDER
    result: dict[str, Any] | None = None
    for provider_name in order:
        provider = PROVIDERS.get(provider_name)
        if provider is None:
            continue
        try:
            result = provider(artist, title, album, int(duration_ms or 0), match)
        except Exception:
            result = None
        if result:
            break

    with LOCK:
        MEMORY[key] = (now, result)
        disk = _load()
        disk[key] = [now, result]
        if len(disk) > CACHE_MAX:
            oldest = sorted(
                disk.items(),
                key=lambda item: item[1][0] if isinstance(item[1], list) else 0,
            )
            for stale, _ in oldest[: len(disk) - CACHE_MAX]:
                disk.pop(stale, None)
        _save(disk)
    return result
