"""Tempo, energy and key estimation from a public 30-second preview.

The music may be playing on another device, so the visualizer cannot capture it.
Instead this module looks the track up in the public iTunes Search API, decodes
the preview with ffmpeg and estimates a few musical features. Results are cached
in memory and on disk. Everything degrades to "unavailable" when the network or
ffmpeg are missing.
"""

from __future__ import annotations

import difflib
import json
import math
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Any

import netguard

SAMPLE_RATE = 8000
PREVIEW_MAX_BYTES = 6 * 1024 * 1024
LOOKUP_TIMEOUT = 8
CACHE_TTL_SECONDS = 30 * 24 * 3600

CACHE_LOCK = threading.Lock()
MEMORY: dict[str, dict[str, Any]] = {}


def cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "spotatui-visualizer" / "analysis.json"


def _load_disk_cache() -> dict[str, Any]:
    try:
        data = json.loads(cache_path().read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_disk_cache(entries: dict[str, Any]) -> None:
    try:
        path = cache_path()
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


def cache_key(artist: str, title: str, duration_ms: int) -> str:
    bucket = round(duration_ms / 1000) if duration_ms else 0
    return f"{normalize(artist)}|{normalize(title)}|{bucket}"


def _similarity(left: str, right: str) -> float:
    return difflib.SequenceMatcher(None, normalize(left), normalize(right)).ratio()


def find_preview(artist: str, title: str, duration_ms: int) -> str | None:
    query = f"{artist} {title}".strip()
    if not query:
        return None
    url = (
        "https://itunes.apple.com/search?"
        + urllib.parse.urlencode(
            {"term": query, "entity": "song", "limit": 10, "country": "US"}
        )
    )
    fetched = netguard.fetch(url, timeout=LOOKUP_TIMEOUT, max_bytes=2 * 1024 * 1024)
    if fetched is None:
        return None
    body, _content_type = fetched
    try:
        payload = json.loads(body)
    except ValueError:
        return None

    best: tuple[float, str] | None = None
    for item in payload.get("results", []):
        preview = item.get("previewUrl")
        if not isinstance(preview, str) or not preview.startswith("https://"):
            continue
        score = _similarity(title, str(item.get("trackName", ""))) * 0.6
        score += _similarity(artist, str(item.get("artistName", ""))) * 0.4
        if duration_ms:
            track_ms = int(item.get("trackTimeMillis") or 0)
            if track_ms:
                delta = abs(track_ms - duration_ms)
                if delta > 20_000:
                    continue
                score *= 1.0 - min(delta, 20_000) / 40_000
        if best is None or score > best[0]:
            best = (score, preview)
    return best[1] if best and best[0] >= 0.35 else None


def download_preview(url: str) -> bytes | None:
    host = urllib.parse.urlparse(url).hostname or ""
    if not host.endswith(".apple.com"):
        return None
    fetched = netguard.fetch(url, timeout=LOOKUP_TIMEOUT, max_bytes=PREVIEW_MAX_BYTES)
    if fetched is None:
        return None
    data, content_type = fetched
    if not content_type.startswith(("audio/", "video/", "application/octet-stream")):
        return None
    return data


def decode_to_samples(data: bytes) -> list[float] | None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    suffix = ".m4a"
    handle = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    try:
        handle.write(data)
        handle.close()
        result = subprocess.run(
            [
                ffmpeg,
                "-v",
                "error",
                "-i",
                handle.name,
                "-f",
                "s16le",
                "-ac",
                "1",
                "-ar",
                str(SAMPLE_RATE),
                "-",
            ],
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
    raw = result.stdout
    if len(raw) < 4020:
        return None
    count = len(raw) // 2
    samples = struct.unpack(f"<{count}h", raw[: count * 2])
    return [value / 32768.0 for value in samples]


def _fft(values: list[float]) -> list[complex]:
    size = len(values)
    result = [complex(value, 0.0) for value in values]
    j = 0
    for index in range(1, size):
        bit = size >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if index < j:
            result[index], result[j] = result[j], result[index]
    length = 2
    while length <= size:
        angle = -2.0 * math.pi / length
        root = complex(math.cos(angle), math.sin(angle))
        half = length >> 1
        for start in range(0, size, length):
            factor = 1.0 + 0.0j
            for offset in range(half):
                even = result[start + offset]
                odd = factor * result[start + offset + half]
                result[start + offset] = even + odd
                result[start + offset + half] = even - odd
                factor *= root
        length <<= 1
    return result


def estimate_bpm(samples: list[float], sample_rate: int = SAMPLE_RATE) -> tuple[float, float]:
    """Onset-envelope autocorrelation. Returns (bpm, confidence 0..1)."""
    hop = max(1, sample_rate // 64)  # ~16 ms
    frame = hop * 2
    if len(samples) < frame * 8:
        return 0.0, 0.0

    envelope = []
    for start in range(0, len(samples) - frame, hop):
        segment = samples[start : start + frame]
        envelope.append(sum(value * value for value in segment) / frame)

    flux = [0.0]
    for index in range(1, len(envelope)):
        flux.append(max(0.0, envelope[index] - envelope[index - 1]))
    mean = sum(flux) / len(flux)
    if mean <= 1e-9:
        return 0.0, 0.0
    flux = [value / mean for value in flux]

    hop_seconds = hop / sample_rate
    min_lag = max(2, int(60.0 / (190.0 * hop_seconds)))
    max_lag = min(len(flux) // 2, int(60.0 / (50.0 * hop_seconds)))
    if max_lag <= min_lag:
        return 0.0, 0.0

    correlations = []
    for lag in range(min_lag, max_lag + 1):
        total = 0.0
        for index in range(len(flux) - lag):
            total += flux[index] * flux[index + lag]
        correlations.append((total / (len(flux) - lag), lag))

    best, lag = max(correlations)
    average = sum(value for value, _ in correlations) / len(correlations)
    if average <= 1e-9 or best <= average * 1.15:
        return 0.0, 0.0

    bpm = 60.0 / (lag * hop_seconds)
    while bpm < 70.0:
        bpm *= 2.0
    while bpm > 180.0:
        bpm /= 2.0
    confidence = min(1.0, (best / average - 1.0) / 1.6)
    return round(bpm, 1), round(confidence, 2)


MAJOR = [
    6.35, 2.23, 3.48, 2.33, 4.38, 4.09,
    2.52, 5.19, 2.39, 3.66, 2.29, 2.88,
]
MINOR = [
    6.33, 2.68, 3.52, 5.38, 2.60, 3.53,
    2.54, 4.75, 3.98, 2.69, 3.34, 3.17,
]
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def spectral_features(
    samples: list[float], sample_rate: int = SAMPLE_RATE
) -> tuple[float, str | None, float]:
    """Brightness 0..1, key name and key confidence."""
    size = 2048
    if len(samples) < size * 4:
        return 0.0, None, 0.0
    step = max(size, (len(samples) - size) // 12)
    chroma = [0.0] * 12
    centroid_total = 0.0
    frames = 0
    window = [0.5 - 0.5 * math.cos(2 * math.pi * i / (size - 1)) for i in range(size)]

    for start in range(0, len(samples) - size, step):
        segment = samples[start : start + size]
        transformed = _fft([segment[i] * window[i] for i in range(size)])
        magnitudes = [abs(value) for value in transformed[: size // 2]]
        weighted = 0.0
        total = 0.0
        for bin_index in range(1, len(magnitudes)):
            frequency = bin_index * sample_rate / size
            if frequency < 55 or frequency > 5000:
                continue
            magnitude = magnitudes[bin_index]
            total += magnitude
            weighted += magnitude * frequency
            pitch = (12.0 * math.log2(frequency / 440.0)) + 69.0
            chroma[int(round(pitch)) % 12] += magnitude
        if total > 0:
            centroid_total += weighted / total
            frames += 1

    if frames == 0:
        return 0.0, None, 0.0

    centroid = centroid_total / frames
    brightness = min(1.0, max(0.0, centroid / 3500.0))

    energy = sum(abs(value) for value in chroma)
    if energy <= 0:
        return round(brightness, 3), None, 0.0
    chroma = [value / energy for value in chroma]

    best_score = -1.0
    best_key = None
    second = -1.0
    for tonic in range(12):
        for profile, mode in ((MAJOR, "major"), (MINOR, "minor")):
            rotated = profile[12 - tonic :] + profile[: 12 - tonic]
            score = sum(chroma[i] * rotated[i] for i in range(12))
            if score > best_score:
                second = best_score
                best_score = score
                best_key = f"{NOTES[tonic]} {mode}"
            elif score > second:
                second = score
    confidence = 0.0
    if best_score > 0:
        confidence = min(1.0, max(0.0, (best_score - max(second, 0.0)) / best_score))
    return round(brightness, 3), best_key, round(confidence, 2)


def analyze(samples: list[float]) -> dict[str, Any]:
    bpm, confidence = estimate_bpm(samples)
    energy = math.sqrt(sum(value * value for value in samples) / max(1, len(samples)))
    brightness, key, key_confidence = spectral_features(samples)
    return {
        "version": 2,
        "bpm": bpm if confidence >= 0.15 else 0.0,
        "confidence": confidence,
        "energy": round(min(1.0, energy / 0.4), 3),
        "brightness": brightness,
        "key": key if key_confidence >= 0.08 else None,
        "key_confidence": key_confidence,
        "analyzed_at": int(time.time()),
        "source": "itunes-preview",
    }


def analyze_track(artist: str, title: str, duration_ms: int) -> dict[str, Any] | None:
    key = cache_key(artist, title, duration_ms)
    now = time.time()
    with CACHE_LOCK:
        entry = MEMORY.get(key)
        if (
            entry
            and entry.get("version") == 2
            and now - entry.get("analyzed_at", 0) < CACHE_TTL_SECONDS
        ):
            return entry

    disk = _load_disk_cache()
    entry = disk.get(key)
    if (
        isinstance(entry, dict)
        and entry.get("version") == 2
        and now - entry.get("analyzed_at", 0) < CACHE_TTL_SECONDS
    ):
        with CACHE_LOCK:
            MEMORY[key] = entry
        return entry

    preview_url = find_preview(artist, title, duration_ms)
    if preview_url is None:
        return None
    audio = download_preview(preview_url)
    if audio is None:
        return None
    samples = decode_to_samples(audio)
    if not samples:
        return None
    result = analyze(samples)

    with CACHE_LOCK:
        MEMORY[key] = result
    disk[key] = result
    if len(disk) > 500:
        oldest = sorted(disk.items(), key=lambda item: item[1].get("analyzed_at", 0))
        for stale, _ in oldest[: len(disk) - 500]:
            disk.pop(stale, None)
    _save_disk_cache(disk)
    return result
