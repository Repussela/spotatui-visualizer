"""Read the playback engine Spotatui is configured to use.

Soloist is Spotify's local player behind Spotatui's Connect device. The Lua
plugin does not expose the engine or audio quality, so the visualizer reads the
three relevant keys from Spotatui's config file. This is a local file read; the
value is cached briefly and never sent anywhere.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Any

LOCK = threading.Lock()
CACHE: dict[str, Any] = {}
CACHE_AT = 0.0
CACHE_MTIME = -1.0
CACHE_SECONDS = 5.0


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base and os.path.isabs(base) else Path.home() / ".config"
    return root / "spotatui" / "config.yml"


def _parse(text: str) -> dict[str, Any]:
    values: dict[str, str] = {}
    in_behavior = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if not line.startswith((" ", "\t")):
            in_behavior = line.strip() == "behavior:"
            continue
        if not in_behavior or ":" not in line:
            continue
        key, value = line.strip().split(":", 1)
        if key in ("playback_engine", "soloist_audio_quality", "streaming_device_name"):
            values[key] = value.strip().strip("\"'")[:120]
    if not values:
        return {}
    return {
        "engine": values.get("playback_engine", ""),
        "quality": values.get("soloist_audio_quality", ""),
        "device_name": values.get("streaming_device_name", ""),
    }


def read() -> dict[str, Any]:
    global CACHE, CACHE_AT, CACHE_MTIME
    now = time.time()
    with LOCK:
        if now - CACHE_AT < CACHE_SECONDS:
            return dict(CACHE)
        path = config_path()
        try:
            stat = path.stat()
        except OSError:
            CACHE = {}
            CACHE_AT = now
            CACHE_MTIME = -1
            return {}
        if stat.st_mtime == CACHE_MTIME and CACHE_AT:
            CACHE_AT = now
            return dict(CACHE)
        try:
            text = path.read_text("utf-8")
        except OSError:
            CACHE = {}
            CACHE_AT = now
            CACHE_MTIME = stat.st_mtime
            return {}
        CACHE = _parse(text)
        CACHE_AT = now
        CACHE_MTIME = stat.st_mtime
        return dict(CACHE)
