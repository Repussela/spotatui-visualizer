#!/usr/bin/env python3
"""Local Spotatui metadata bridge, cover proxy and configuration store.

The visualizer never captures or plays audio: the music may run on another
device. This server only receives what the Spotatui plugin reports, proxies
public cover art for palette extraction and answers a few read-only endpoints.
All APIs require the local token except /api/health and /api/version.
"""

from __future__ import annotations

import argparse
import base64
import hmac
import json
import os
import re
import secrets
import shutil
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import analysis
import art
import export
import graph
import history_import
import insights
import lyrics
import netguard
import recap
import related
import spotatui_info
import stats
import translate
import video

VERSION = "0.18.0"
BRIDGE_VERSION = 1

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"

LOCK = threading.Lock()
ANALYSIS_LOCK = threading.Lock()
CONFIG_LOCK = threading.Lock()
STATS_LOCK = threading.Lock()
STATE: dict[str, Any] = {
    "track": None,
    "is_playing": False,
    "progress_ms": 0,
    "duration_ms": 0,
    "lyrics": {"status": "not_started", "synced": False, "lines": []},
    "updated_at_ms": 0,
}

COVER_CACHE: dict[str, tuple[float, bytes, str]] = {}
COVER_TTL_SECONDS = 3600.0
COVER_CACHE_MAX = 32
COVER_MAX_BYTES = 8 * 1024 * 1024

NAMES_LOCK = threading.Lock()
COMMAND_LOCK = threading.Lock()
PLAYER_LOCK = threading.Lock()

COMMANDS: list[dict[str, Any]] = []
COMMAND_TTL_MS = 20_000
COMMAND_MAX = 32
PLAYER: dict[str, Any] = {}

TRANSPARENT_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

DEFAULT_CONFIG: dict[str, Any] = {
    "mode": "cover",
    "lyricLines": 8,
    "showLyrics": True,
    "effects": True,
    "intensity": 70,
    "offsetMs": 0,
    "tempo": True,
    "externalLyrics": True,
    "lyricsSource": "auto",
    "translateTarget": "es",
    "fontFamily": "inter",
    "fontScale": 1.0,
    "flowVideo": True,
    "offsets": {},
}
MODES = {
    "cover",
    "karaoke",
    "visualizer",
    "cinematic",
    "minimal",
    "stats",
    "discover",
    "player",
    "bilingual",
    "graph",
    "flow",
}
LYRICS_SOURCES = {"auto", "lrclib", "netease", "genius", "lyrics.ovh"}
FONT_FAMILIES = {"inter", "system", "serif", "mono", "rounded", "humanist"}


def cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".cache"
    return root / "spotatui-visualizer"


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".config"
    return root / "spotatui-visualizer" / "config.json"


def load_or_create_token() -> str:
    directory = cache_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "token"
    try:
        token = path.read_text("utf-8").strip()
        if len(token) >= 20:
            return token
    except OSError:
        pass
    token = secrets.token_urlsafe(32)
    path.write_text(token + "\n", "utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return token


TOKEN = load_or_create_token()


def _sanitize_config(raw: Any) -> dict[str, Any]:
    config = dict(DEFAULT_CONFIG)
    if not isinstance(raw, dict):
        return config
    if raw.get("mode") in MODES:
        config["mode"] = raw["mode"]
    for key, low, high in (
        ("lyricLines", 3, 14),
        ("intensity", 0, 100),
        ("offsetMs", -2000, 2000),
    ):
        try:
            value = int(raw.get(key, config[key]))
        except (TypeError, ValueError):
            continue
        config[key] = max(low, min(high, value))
    for key in ("showLyrics", "effects", "tempo", "externalLyrics", "flowVideo"):
        if isinstance(raw.get(key), bool):
            config[key] = raw[key]
    if raw.get("lyricsSource") in LYRICS_SOURCES:
        config["lyricsSource"] = raw["lyricsSource"]
    if raw.get("translateTarget") in translate.ALLOWED_TARGETS:
        config["translateTarget"] = raw["translateTarget"]
    if raw.get("fontFamily") in FONT_FAMILIES:
        config["fontFamily"] = raw["fontFamily"]
    try:
        scale = float(raw.get("fontScale", config["fontScale"]))
    except (TypeError, ValueError):
        scale = config["fontScale"]
    config["fontScale"] = round(max(0.8, min(1.4, scale)), 2)
    offsets = raw.get("offsets")
    if isinstance(offsets, dict):
        cleaned: dict[str, int] = {}
        for name, value in list(offsets.items())[:500]:
            if not isinstance(name, str) or not name:
                continue
            try:
                milliseconds = int(value)
            except (TypeError, ValueError):
                continue
            cleaned[name[:200]] = max(-2000, min(2000, milliseconds))
        config["offsets"] = cleaned
    return config


def read_config() -> tuple[dict[str, Any], bool]:
    path = config_path()
    try:
        raw = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return dict(DEFAULT_CONFIG), False
    return _sanitize_config(raw), True


def write_config(config: dict[str, Any]) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(config, ensure_ascii=False, indent=2), "utf-8")
    temp.replace(path)


IMPORTS_LOCK = threading.Lock()


def imports_root() -> Path:
    return cache_dir() / "imports"


def _import_session(session: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{32}", session or ""):
        raise ValueError("invalid session")
    return session


def _import_dir(session: str) -> Path:
    return imports_root() / _import_session(session)


def _cleanup_imports() -> None:
    root = imports_root()
    if not root.is_dir():
        return
    cutoff = time.time() - 24 * 3600
    try:
        children = list(root.iterdir())
    except OSError:
        return
    for child in children:
        try:
            if child.is_dir() and child.stat().st_mtime < cutoff:
                shutil.rmtree(child, ignore_errors=True)
        except OSError:
            continue


def context_names_path() -> Path:
    return cache_dir() / "context-names.json"


def read_context_names() -> dict[str, str]:
    try:
        raw = json.loads(context_names_path().read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {
        name: value
        for name, value in raw.items()
        if isinstance(name, str) and isinstance(value, str)
    }


def context_images_path() -> Path:
    return cache_dir() / "context-images.json"


def read_context_images() -> dict[str, str]:
    try:
        raw = json.loads(context_images_path().read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {
        name: value
        for name, value in raw.items()
        if isinstance(name, str) and isinstance(value, str)
    }


def write_context_images(mapping: dict[str, str]) -> int:
    cleaned: dict[str, str] = {}
    for name, value in list(mapping.items())[:5000]:
        if not isinstance(name, str) or not isinstance(value, str):
            continue
        key = name.strip()[:300]
        label = value.strip()[:500]
        if key and label.startswith(("http://", "https://")):
            cleaned[key] = label
    path = context_images_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(cleaned, ensure_ascii=False), "utf-8")
    temp.replace(path)
    return len(cleaned)


def write_context_names(mapping: dict[str, str]) -> int:
    cleaned: dict[str, str] = {}
    for name, value in list(mapping.items())[:5000]:
        if not isinstance(name, str) or not isinstance(value, str):
            continue
        key = name.strip()[:300]
        label = value.strip()[:300]
        if key and label:
            cleaned[key] = label
    path = context_names_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(cleaned, ensure_ascii=False), "utf-8")
    temp.replace(path)
    return len(cleaned)


def _cached_cover(url: str) -> tuple[bytes, str] | None:
    now = time.time()
    with LOCK:
        entry = COVER_CACHE.get(url)
        if entry and now - entry[0] < COVER_TTL_SECONDS:
            return entry[1], entry[2]
        if entry:
            COVER_CACHE.pop(url, None)
    fetched = netguard.fetch(url, max_bytes=COVER_MAX_BYTES)
    if fetched is None:
        return None
    data, content_type = fetched
    if not content_type.startswith("image/"):
        return None
    with LOCK:
        if len(COVER_CACHE) >= COVER_CACHE_MAX:
            oldest = min(COVER_CACHE.items(), key=lambda item: item[1][0])[0]
            COVER_CACHE.pop(oldest, None)
        COVER_CACHE[url] = (time.time(), data, content_type)
    return data, content_type


def _json_response(handler: BaseHTTPRequestHandler, status: int, data: Any) -> None:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(payload)))
    handler.end_headers()
    handler.wfile.write(payload)


class Handler(BaseHTTPRequestHandler):
    server_version = "SpotatuiVisualizer/2"
    started_at = time.time()

    def log_message(self, _format: str, *_args: Any) -> None:
        # No track names or lyric text in the server log.
        return

    def _authorized(self, parsed) -> bool:
        header = self.headers.get("X-Visualizer-Token", "")
        if header and hmac.compare_digest(header, TOKEN):
            return True
        # `<img src>` cannot send headers; only the cover uses this fallback.
        query_token = parse_qs(parsed.query).get("t", [""])[0]
        return bool(query_token) and hmac.compare_digest(query_token, TOKEN)

    def _require_token(self, parsed) -> bool:
        if self._authorized(parsed):
            return True
        _json_response(self, 401, {"error": "unauthorized"})
        return False

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path in ("/", "/index.html"):
            self._index()
            return
        if path == "/app.js":
            self._file("app.js", "text/javascript; charset=utf-8")
            return
        if path == "/style.css":
            self._file("style.css", "text/css; charset=utf-8")
            return
        if path == "/api/health":
            _json_response(
                self,
                200,
                {
                    "ok": True,
                    "uptime_s": round(time.time() - self.started_at, 1),
                    "version": VERSION,
                },
            )
            return
        if path == "/api/version":
            _json_response(
                self,
                200,
                {
                    "version": VERSION,
                    "bridge_version": BRIDGE_VERSION,
                    "token_required": True,
                },
            )
            return
        if not self._require_token(parsed):
            return
        if path == "/api/state":
            now = int(time.time() * 1000)
            with LOCK:
                state = dict(STATE)
            state["bridge_connected"] = now - state["updated_at_ms"] < 3_000
            _json_response(
                self,
                200,
                {
                    "state": state,
                    "server_time_ms": now,
                    "player": read_player(),
                    "engine": spotatui_info.read(),
                },
            )
            return
        if path == "/api/config":
            with CONFIG_LOCK:
                config, stored = read_config()
            _json_response(self, 200, {"config": config, "stored": stored})
            return
        if path == "/api/art":
            query = parse_qs(parsed.query)
            kind = query.get("type", ["track"])[0]
            name = query.get("name", [""])[0]
            artist = query.get("artist", [""])[0]
            found = art.lookup(kind, name, artist)
            if not found:
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Cache-Control", "public, max-age=86400")
                self.send_header("Content-Length", str(len(TRANSPARENT_PNG)))
                self.end_headers()
                self.wfile.write(TRANSPARENT_PNG)
                return
            self.send_response(302)
            self.send_header("Location", found)
            self.send_header("Cache-Control", "public, max-age=604800")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/api/cover":
            url = parse_qs(parsed.query).get("url", [""])[0]
            if not url:
                _json_response(self, 400, {"error": "missing url"})
                return
            cover = _cached_cover(url)
            if cover is None:
                _json_response(self, 404, {"error": "cover unavailable"})
                return
            data, content_type = cover
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path == "/api/import/preview":
            session = parse_qs(parsed.query).get("session", [""])[0]
            try:
                directory = _import_dir(session)
                if not directory.is_dir():
                    raise ValueError("session not found")
                summary = history_import.preview(directory)
            except (ValueError, history_import.ImportError) as error:
                _json_response(self, 400, {"error": str(error)})
                return
            _json_response(self, 200, summary)
            return
        if path == "/api/lyrics":
            query = parse_qs(parsed.query)
            artist = query.get("artist", [""])[0].strip()
            title = query.get("title", [""])[0].strip()
            album = query.get("album", [""])[0].strip()
            source = query.get("source", ["auto"])[0]
            if not artist or not title:
                _json_response(self, 400, {"error": "artist and title are required"})
                return
            if len(artist) > 200 or len(title) > 200 or len(album) > 200:
                _json_response(self, 400, {"error": "query too long"})
                return
            if source not in LYRICS_SOURCES:
                _json_response(self, 400, {"error": "unsupported source"})
                return
            try:
                duration = int(query.get("duration_ms", ["0"])[0] or 0)
            except ValueError:
                duration = 0
            try:
                match = int(query.get("match", ["0"])[0] or 0)
            except ValueError:
                match = 0
            if match < 0 or match > 20:
                _json_response(self, 400, {"error": "match out of range"})
                return
            try:
                found = lyrics.resolve(artist, title, album, duration, source, match)
            except Exception as error:
                _json_response(self, 500, {"error": str(error)})
                return
            if not found:
                _json_response(self, 200, {"available": False})
                return
            _json_response(self, 200, {"available": True, **found})
            return
        if path == "/api/analysis":
            query = parse_qs(parsed.query)
            artist = query.get("artist", [""])[0].strip()
            title = query.get("title", [""])[0].strip()
            try:
                duration = int(query.get("duration_ms", ["0"])[0])
            except ValueError:
                duration = 0
            if not artist or not title:
                _json_response(self, 400, {"error": "missing artist or title"})
                return
            with ANALYSIS_LOCK:
                result = analysis.analyze_track(artist, title, duration)
            if result is None:
                # No preview or no match: not an error, just no tempo.
                _json_response(self, 200, {"available": False, "bpm": 0})
                return
            _json_response(self, 200, result)
            return
        if path == "/api/stats":
            period = parse_qs(parsed.query).get("period", ["30d"])[0]
            if period not in stats.PERIODS:
                _json_response(self, 400, {"error": "unsupported period"})
                return
            try:
                with STATS_LOCK:
                    stats.refresh()
                    summary = stats.summary(period)
                    daily = stats.daily(period)
                    calendar = stats.heatmap(365)
            except Exception as error:  # a broken history file must not kill the page
                _json_response(self, 500, {"error": str(error)})
                return
            _json_response(
                self,
                200,
                {
                    "period": period,
                    "summary": summary,
                    "daily": daily,
                    "heatmap": calendar,
                },
            )
            return
        if path == "/api/insights":
            period = parse_qs(parsed.query).get("period", ["30d"])[0]
            if period not in stats.PERIODS:
                _json_response(self, 400, {"error": "unsupported period"})
                return
            try:
                with STATS_LOCK:
                    stats.refresh()
                    names = read_context_names()
                    images = read_context_images()
                    overview = insights.overview(period, names=names, images=images)
                    recommendations = insights.recommendations(period)
            except Exception as error:
                _json_response(self, 500, {"error": str(error)})
                return
            _json_response(
                self,
                200,
                {
                    "period": period,
                    "overview": overview,
                    "recommendations": recommendations,
                },
            )
            return
        if path == "/api/graph":
            period = parse_qs(parsed.query).get("period", ["30d"])[0]
            if period not in stats.PERIODS:
                _json_response(self, 400, {"error": "unsupported period"})
                return
            try:
                with STATS_LOCK:
                    stats.refresh()
                    names = read_context_names()
                    images = read_context_images()
                payload = graph.build(period, names=names, images=images)
            except Exception as error:
                _json_response(self, 500, {"error": str(error)})
                return
            _json_response(self, 200, payload)
            return
        if path == "/api/video":
            query = parse_qs(parsed.query)
            title = query.get("title", [""])[0].strip()[:200]
            artist = query.get("artist", [""])[0].strip()[:200]
            if not title:
                _json_response(self, 400, {"error": "title is required"})
                return
            found = video.lookup(artist, title)
            _json_response(
                self,
                200,
                {"available": bool(found), "video": found},
            )
            return
        if path == "/api/graph/related":
            period = parse_qs(parsed.query).get("period", ["30d"])[0]
            if period not in stats.PERIODS:
                _json_response(self, 400, {"error": "unsupported period"})
                return
            try:
                with STATS_LOCK:
                    stats.refresh()
                    overview = insights.overview(
                        period,
                        names=read_context_names(),
                        images=read_context_images(),
                    )
                seeds = [
                    artist["name"]
                    for artist in overview.get("artists", [])
                    if artist.get("name")
                ][: related.MAX_SEEDS]
                found = related.for_artists(seeds)
                payload = graph.related(found)
            except Exception as error:
                _json_response(self, 500, {"error": str(error)})
                return
            payload["period"] = period
            payload["seeds"] = seeds
            payload["available"] = bool(payload.get("nodes"))
            _json_response(self, 200, payload)
            return
        if path == "/api/insights/related":
            period = parse_qs(parsed.query).get("period", ["30d"])[0]
            if period not in stats.PERIODS:
                _json_response(self, 400, {"error": "unsupported period"})
                return
            try:
                with STATS_LOCK:
                    stats.refresh()
                    overview = insights.overview(
                        period,
                        names=read_context_names(),
                        images=read_context_images(),
                    )
                seeds = [
                    artist["name"]
                    for artist in overview.get("artists", [])
                    if artist.get("name")
                ][: related.MAX_SEEDS]
                found = related.for_artists(seeds)
            except Exception as error:
                _json_response(self, 500, {"error": str(error)})
                return
            _json_response(
                self,
                200,
                {
                    "period": period,
                    "seeds": seeds,
                    "related": found,
                    "available": bool(found),
                },
            )
            return
        if path == "/api/insights/export":
            query = parse_qs(parsed.query)
            period = query.get("period", ["30d"])[0]
            fmt = query.get("format", ["html"])[0]
            if period not in stats.PERIODS:
                _json_response(self, 400, {"error": "unsupported period"})
                return
            if fmt not in ("html", "json"):
                _json_response(self, 400, {"error": "unsupported format"})
                return
            try:
                with STATS_LOCK:
                    stats.refresh()
                    overview = insights.overview(
                        period,
                        names=read_context_names(),
                        images=read_context_images(),
                    )
                    recommendations = insights.recommendations(period)
                seeds = [
                    artist["name"]
                    for artist in overview.get("artists", [])
                    if artist.get("name")
                ][: related.MAX_SEEDS]
                recommendations["related"] = related.for_artists(seeds)
                payload = {
                    "period": period,
                    "overview": overview,
                    "recommendations": recommendations,
                }
            except Exception as error:
                _json_response(self, 500, {"error": str(error)})
                return
            if fmt == "json":
                body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
                content_type = "application/json; charset=utf-8"
            else:
                body = export.render_recommendations_html(payload).encode("utf-8")
                content_type = "text/html; charset=utf-8"
            filename = f"spotatui-descubrir-{period}.{fmt}"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Disposition", f'attachment; filename="{filename}"'
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/recap":
            period = parse_qs(parsed.query).get("period", ["year"])[0]
            try:
                with STATS_LOCK:
                    stats.refresh()
                    payload = recap.build(period)
            except ValueError as error:
                _json_response(self, 400, {"error": str(error)})
                return
            except Exception as error:
                _json_response(self, 500, {"error": str(error)})
                return
            _json_response(self, 200, payload)
            return
        if path == "/api/achievements":
            try:
                with STATS_LOCK:
                    stats.refresh()
                    unlocked = recap.achievements()
            except Exception as error:
                _json_response(self, 500, {"error": str(error)})
                return
            _json_response(self, 200, {"achievements": unlocked})
            return
        if path == "/api/recap/export":
            query = parse_qs(parsed.query)
            period = query.get("period", ["year"])[0]
            fmt = query.get("format", ["html"])[0]
            if fmt not in ("html", "json"):
                _json_response(self, 400, {"error": "unsupported format"})
                return
            try:
                with STATS_LOCK:
                    stats.refresh()
                    payload = recap.build(period)
                    unlocked = recap.achievements()
            except ValueError as error:
                _json_response(self, 400, {"error": str(error)})
                return
            except Exception as error:
                _json_response(self, 500, {"error": str(error)})
                return
            if fmt == "json":
                body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
                content_type = "application/json; charset=utf-8"
            else:
                body = export.render_html(payload, unlocked).encode("utf-8")
                content_type = "text/html; charset=utf-8"
            filename = f"spotatui-recap-{period}.{fmt}"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Disposition", f'attachment; filename="{filename}"'
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        _json_response(self, 404, {"error": "not found"})

    def do_POST(self) -> None:
        self._write()

    def do_PUT(self) -> None:
        self._write()

    def _write(self) -> None:
        parsed = urlparse(self.path)
        if not self._require_token(parsed):
            return
        if parsed.path == "/api/config":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 200_000:
                    raise ValueError("invalid body length")
                raw = json.loads(self.rfile.read(length))
                config = _sanitize_config(raw)
                with CONFIG_LOCK:
                    write_config(config)
                _json_response(self, 200, {"config": config})
            except (ValueError, json.JSONDecodeError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path == "/api/command":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 20_000:
                    raise ValueError("invalid body length")
                raw = json.loads(self.rfile.read(length))
                command = _validate_command(raw)
                queued = queue_command(command)
                _json_response(self, 200, {"ok": True, "queued": queued})
            except (ValueError, json.JSONDecodeError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path == "/api/player":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 1_000_000:
                    raise ValueError("invalid body length")
                player = write_player(json.loads(self.rfile.read(length)))
                _json_response(
                    self,
                    200,
                    {
                        "ok": True,
                        "queue": len(player["queue"]["items"]),
                        "album_tracks": len(player["album"]["tracks"])
                        if player["album"]
                        else 0,
                    },
                )
            except (ValueError, json.JSONDecodeError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path == "/api/import/upload":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 200_000_000:
                    raise ValueError("invalid body length")
                session = parse_qs(parsed.query).get("session", [""])[0]
                if session:
                    session = _import_session(session)
                else:
                    session = uuid.uuid4().hex
                name = unquote(self.headers.get("X-File-Name", "")).strip()
                safe = Path(name).name
                if Path(safe).suffix.lower() not in (".json", ".zip"):
                    raise ValueError("only .json or .zip files are accepted")
                data = self.rfile.read(length)
                with IMPORTS_LOCK:
                    _cleanup_imports()
                    directory = imports_root() / session
                    directory.mkdir(parents=True, exist_ok=True)
                    target = directory / safe
                    counter = 1
                    while target.exists():
                        target = directory / f"{Path(safe).stem}-{counter}{Path(safe).suffix}"
                        counter += 1
                    target.write_bytes(data)
                    files = len(list(directory.glob("*")))
                _json_response(
                    self, 200, {"ok": True, "session": session, "files": files}
                )
            except (ValueError, OSError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path == "/api/import/commit":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 20_000:
                    raise ValueError("invalid body length")
                raw = json.loads(self.rfile.read(length))
                session = raw.get("session") if isinstance(raw, dict) else None
                directory = _import_dir(str(session or ""))
                if not directory.is_dir():
                    raise ValueError("session not found")
                summary = history_import.commit(directory)
                shutil.rmtree(directory, ignore_errors=True)
                _json_response(self, 200, summary)
            except (ValueError, OSError, json.JSONDecodeError, history_import.ImportError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path == "/api/import/cancel":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 20_000:
                    raise ValueError("invalid body length")
                raw = json.loads(self.rfile.read(length))
                session = raw.get("session") if isinstance(raw, dict) else None
                directory = _import_dir(str(session or ""))
                shutil.rmtree(directory, ignore_errors=True)
                _json_response(self, 200, {"ok": True})
            except (ValueError, OSError, json.JSONDecodeError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path == "/api/transliterate":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 200_000:
                    raise ValueError("invalid body length")
                raw = json.loads(self.rfile.read(length))
                lines = raw.get("lines") if isinstance(raw, dict) else None
                if not isinstance(lines, list) or not lines or len(lines) > 600:
                    raise ValueError("lines must be a non-empty array")
                cleaned = []
                for line in lines:
                    if not isinstance(line, str):
                        raise ValueError("lines must contain strings")
                    cleaned.append(line[:500])
                translated = translate.romanize_lines(cleaned)
                if translated is None:
                    _json_response(self, 200, {"available": False})
                else:
                    _json_response(
                        self,
                        200,
                        {"available": True, "target": "romaji", "lines": translated},
                    )
            except (ValueError, json.JSONDecodeError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path == "/api/translate":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 200_000:
                    raise ValueError("invalid body length")
                raw = json.loads(self.rfile.read(length))
                if not isinstance(raw, dict):
                    raise ValueError("body must be an object")
                target = str(raw.get("target") or "es")
                lines = raw.get("lines")
                if target not in translate.ALLOWED_TARGETS:
                    raise ValueError("unsupported target")
                if not isinstance(lines, list) or not lines or len(lines) > 600:
                    raise ValueError("lines must be a non-empty array")
                cleaned = []
                for line in lines:
                    if not isinstance(line, str):
                        raise ValueError("lines must contain strings")
                    cleaned.append(line[:500])
                translated = translate.translate_lines(cleaned, target)
                if translated is None:
                    _json_response(self, 200, {"available": False})
                else:
                    _json_response(
                        self,
                        200,
                        {"available": True, "target": target, "lines": translated},
                    )
            except (ValueError, json.JSONDecodeError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path == "/api/context-images":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 2_000_000:
                    raise ValueError("invalid body length")
                raw = json.loads(self.rfile.read(length))
                mapping = raw.get("images") if isinstance(raw, dict) else None
                if not isinstance(mapping, dict):
                    raise ValueError("images must be an object")
                with NAMES_LOCK:
                    count = write_context_images(mapping)
                _json_response(self, 200, {"ok": True, "images": count})
            except (ValueError, json.JSONDecodeError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path == "/api/context-names":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 1_000_000:
                    raise ValueError("invalid body length")
                raw = json.loads(self.rfile.read(length))
                mapping = raw.get("names") if isinstance(raw, dict) else None
                if not isinstance(mapping, dict):
                    raise ValueError("names must be an object")
                with NAMES_LOCK:
                    count = write_context_names(mapping)
                _json_response(self, 200, {"ok": True, "names": count})
            except (ValueError, json.JSONDecodeError) as error:
                _json_response(self, 400, {"error": str(error)})
            return
        if parsed.path != "/api/state":
            _json_response(self, 404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1_000_000:
                raise ValueError("invalid body length")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict) or data.get("bridge_version") != BRIDGE_VERSION:
                raise ValueError("unsupported bridge payload")
            if not isinstance(data.get("lyrics"), dict):
                data["lyrics"] = {
                    "status": "not_started",
                    "synced": False,
                    "lines": [],
                }
            if not isinstance(data.get("track"), dict):
                data["track"] = None
            data["updated_at_ms"] = int(time.time() * 1000)
            with LOCK:
                STATE.clear()
                STATE.update(data)
            _json_response(self, 200, {"ok": True, "commands": drain_commands()})
        except (ValueError, json.JSONDecodeError) as error:
            _json_response(self, 400, {"error": str(error)})

    def _index(self) -> None:
        content = (WEB / "index.html").read_text("utf-8")
        content = content.replace("__VIZ_TOKEN__", TOKEN)
        payload = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _file(self, name: str, content_type: str) -> None:
        content = (WEB / name).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)



ALLOWED_COMMANDS = {
    "play",
    "pause",
    "next",
    "previous",
    "seek",
    "volume",
    "shuffle",
    "repeat",
    "play_uri",
    "transfer",
    "refresh_player",
}
MAX_SONGS = 100


def _clean_text(value: Any, limit: int = 300) -> str:
    return value.strip()[:limit] if isinstance(value, str) else ""


def _clean_song(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    uri = _clean_text(raw.get("uri"))
    title = _clean_text(raw.get("title"))
    if not uri and not title:
        return None
    artists = raw.get("artists")
    if not isinstance(artists, list):
        artists = []
    return {
        "uri": uri,
        "title": title,
        "artists": [_clean_text(name, 120) for name in artists[:6] if _clean_text(name, 120)],
        "album": _clean_text(raw.get("album")),
        "album_id": _clean_text(raw.get("album_id")),
        "duration_ms": max(0, int(raw.get("duration_ms") or 0)),
        "track_number": max(0, int(raw.get("track_number") or 0)),
        "image_url": _clean_text(raw.get("image_url"), 1000),
        "is_local": bool(raw.get("is_local")),
    }


def _clean_player(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("player payload must be an object")
    queue = raw.get("queue") if isinstance(raw.get("queue"), dict) else {}
    album = raw.get("album") if isinstance(raw.get("album"), dict) else None
    items = queue.get("items")
    if not isinstance(items, list):
        items = []
    cleaned_items = []
    for item in items[:MAX_SONGS]:
        song = _clean_song(item)
        if song:
            cleaned_items.append(song)
    cleaned_album = None
    if album:
        tracks = album.get("tracks")
        if not isinstance(tracks, list):
            tracks = []
        cleaned_tracks = []
        for track in tracks[:MAX_SONGS]:
            song = _clean_song(track)
            if song:
                cleaned_tracks.append(song)
        if cleaned_tracks or _clean_text(album.get("name")):
            cleaned_album = {
                "id": _clean_text(album.get("id")),
                "uri": _clean_text(album.get("uri")),
                "name": _clean_text(album.get("name")),
                "image_url": _clean_text(album.get("image_url"), 1000),
                "release_date": _clean_text(album.get("release_date")),
                "total_tracks": max(0, int(album.get("total_tracks") or 0)),
                "tracks": cleaned_tracks,
            }
    devices = raw.get("devices")
    if not isinstance(devices, list):
        devices = []
    cleaned_devices = []
    for item in devices[:50]:
        if not isinstance(item, dict):
            continue
        name = _clean_text(item.get("name"), 120)
        if not name:
            continue
        volume = item.get("volume_percent")
        try:
            volume = int(volume) if volume is not None else None
        except (TypeError, ValueError):
            volume = None
        cleaned_devices.append(
            {
                "id": _clean_text(item.get("id"), 300),
                "name": name,
                "kind": _clean_text(item.get("kind"), 40),
                "is_active": bool(item.get("is_active")),
                "volume_percent": (
                    max(0, min(100, volume)) if isinstance(volume, int) else None
                ),
            }
        )
    return {
        "queue": {
            "current": _clean_song(queue.get("current")),
            "items": cleaned_items,
        },
        "album": cleaned_album,
        "devices": cleaned_devices,
        "updated_at_ms": int(time.time() * 1000),
    }


def _validate_command(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("command must be an object")
    action = _clean_text(raw.get("action"), 40)
    if action not in ALLOWED_COMMANDS:
        raise ValueError("unsupported action")
    command: dict[str, Any] = {
        "action": action,
        "created_at_ms": int(time.time() * 1000),
    }
    if action == "seek":
        position = raw.get("position_ms")
        if not isinstance(position, (int, float)) or isinstance(position, bool):
            raise ValueError("position_ms must be a number")
        command["position_ms"] = int(min(86_400_000, max(0, position)))
    elif action == "volume":
        percent = raw.get("percent")
        if not isinstance(percent, (int, float)) or isinstance(percent, bool):
            raise ValueError("percent must be a number")
        command["percent"] = int(min(100, max(0, percent)))
    elif action == "shuffle":
        on = raw.get("on")
        if not isinstance(on, bool):
            raise ValueError("on must be a boolean")
        command["on"] = on
    elif action == "repeat":
        mode = _clean_text(raw.get("mode"), 20)
        if mode not in ("off", "context", "track"):
            raise ValueError("mode must be off, context or track")
        command["mode"] = mode
    elif action == "play_uri":
        uri = _clean_text(raw.get("uri"), 300)
        if not uri.startswith("spotify:") or any(char.isspace() for char in uri):
            raise ValueError("uri must be a spotify uri")
        command["uri"] = uri
    elif action == "transfer":
        device_id = _clean_text(raw.get("device_id"), 300)
        if not device_id or any(char.isspace() for char in device_id):
            raise ValueError("device_id must be a non-empty identifier")
        command["device_id"] = device_id
        device_name = _clean_text(raw.get("device_name"), 120)
        if device_name:
            command["device_name"] = device_name
    return command


def queue_command(command: dict[str, Any]) -> int:
    now = int(time.time() * 1000)
    with COMMAND_LOCK:
        COMMANDS[:] = [
            item
            for item in COMMANDS
            if now - int(item.get("created_at_ms", 0)) <= COMMAND_TTL_MS
        ]
        COMMANDS.append(command)
        del COMMANDS[:-COMMAND_MAX]
        return len(COMMANDS)


def drain_commands() -> list[dict[str, Any]]:
    now = int(time.time() * 1000)
    with COMMAND_LOCK:
        commands = [
            item
            for item in COMMANDS
            if now - int(item.get("created_at_ms", 0)) <= COMMAND_TTL_MS
        ]
        COMMANDS.clear()
    return commands


def write_player(raw: Any) -> dict[str, Any]:
    player = _clean_player(raw)
    with PLAYER_LOCK:
        PLAYER.clear()
        PLAYER.update(player)
    return player


def read_player() -> dict[str, Any] | None:
    with PLAYER_LOCK:
        return dict(PLAYER) if PLAYER else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=47621)
    args = parser.parse_args()

    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Spotatui Visualizer {VERSION}: http://127.0.0.1:{args.port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
