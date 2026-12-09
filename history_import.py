"""Import Spotify's official listening history into the local statistics index.

The browser uploads the ZIP or JSON files to the local server; nothing leaves the
machine. Both Spotify formats are supported:

* **Extended streaming history** (``Streaming_History_Audio_*.json``): ``ts``,
  ``ms_played``, ``master_metadata_*`` and episode/audiobook fields.
* **Classic streaming history** (``StreamingHistory_music_*.json`` and
  ``StreamingHistory_podcast_*.json``): ``endTime``, names and ``msPlayed``.

Imported rows go through the same normalisation and ``dedup_key`` as the
Spotatui history, so importing the same file twice is harmless.
"""

from __future__ import annotations

import json
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

import stats

MAX_FILE_BYTES = 200 * 1024 * 1024
MAX_ZIP_ENTRY_BYTES = 100 * 1024 * 1024
MAX_TOTAL_BYTES = 500 * 1024 * 1024
MAX_FILES = 50
QUALIFIED_MS = 30_000
SUPPORTED = {".json", ".zip"}


class ImportError(ValueError):
    """The uploaded files do not contain a usable Spotify history."""


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _basic_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        parsed = None
    if parsed is None:
        for pattern in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                parsed = datetime.strptime(text, pattern)
            except ValueError:
                continue
            break
    if parsed is None:
        return None
    # The classic export writes local wall-clock times without an offset.
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed.astimezone(timezone.utc)


def _item_id(uri: str) -> str:
    if not uri.startswith("spotify:"):
        return ""
    parts = uri.split(":")
    return parts[-1] if len(parts) >= 3 else ""


def _normalise(
    *,
    started: datetime,
    listened_ms: int,
    title: str,
    artists: list[str],
    album: str,
    item_kind: str,
    item_uri: str,
    source: str,
) -> dict[str, Any] | None:
    if not title:
        return None
    ended = started + timedelta(milliseconds=listened_ms)
    raw = {
        "started_at": started.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ended_at": ended.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "listened_ms": listened_ms,
        "duration_ms": 0,
        "qualified": listened_ms >= QUALIFIED_MS,
        "title": title,
        "artists": artists,
        "album": album,
        "item_kind": item_kind,
        "item_id": _item_id(item_uri),
        "item_uri": item_uri,
        "context_uri": "",
        "source": source,
    }
    return stats._record(raw)


def _extended(raw: dict[str, Any]) -> dict[str, Any] | None:
    started = stats._parse_timestamp(raw.get("ts"))
    if started is None:
        return None
    listened_ms = max(0, stats._as_int(raw.get("ms_played")))
    track = _text(raw.get("master_metadata_track_name"))
    artist = _text(raw.get("master_metadata_album_artist_name"))
    album = _text(raw.get("master_metadata_album_album_name"))
    track_uri = _text(raw.get("spotify_track_uri"))
    if track:
        return _normalise(
            started=started,
            listened_ms=listened_ms,
            title=track,
            artists=[artist] if artist else [],
            album=album,
            item_kind="track",
            item_uri=track_uri,
            source="spotify-import",
        )

    episode = _text(raw.get("episode_name")) or _text(
        raw.get("audiobook_chapter_title")
    )
    show = _text(raw.get("episode_show_name")) or _text(raw.get("audiobook_title"))
    episode_uri = _text(raw.get("spotify_episode_uri")) or _text(
        raw.get("spotify_audiobook_uri")
    )
    if episode:
        return _normalise(
            started=started,
            listened_ms=listened_ms,
            title=episode,
            artists=[],
            album=show,
            item_kind="episode",
            item_uri=episode_uri,
            source="spotify-import",
        )
    return None


def _classic(raw: dict[str, Any]) -> dict[str, Any] | None:
    ended = _basic_timestamp(raw.get("endTime"))
    if ended is None:
        return None
    listened_ms = max(0, stats._as_int(raw.get("msPlayed")))
    started = ended - timedelta(milliseconds=listened_ms)
    track = _text(raw.get("trackName"))
    artist = _text(raw.get("artistName"))
    if track:
        return _normalise(
            started=started,
            listened_ms=listened_ms,
            title=track,
            artists=[artist] if artist else [],
            album="",
            item_kind="track",
            item_uri="",
            source="spotify-import-basic",
        )
    episode = _text(raw.get("episodeName"))
    podcast = _text(raw.get("podcastName"))
    if episode:
        return _normalise(
            started=started,
            listened_ms=listened_ms,
            title=episode,
            artists=[],
            album=podcast,
            item_kind="episode",
            item_uri="",
            source="spotify-import-basic",
        )
    return None


def _spotify_record(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    if raw.get("ts") and (
        raw.get("master_metadata_track_name")
        or raw.get("episode_name")
        or raw.get("audiobook_chapter_title")
    ):
        return _extended(raw)
    if raw.get("endTime") and (raw.get("trackName") or raw.get("podcastName")):
        return _classic(raw)
    return None


def _json_items(payload: Any) -> Iterable[Any]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("items", "data", "history"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
        return [payload]
    return []


def _payloads(path: Path) -> Iterable[tuple[str, bytes]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            raise ImportError(f"{path.name}: archivo demasiado grande")
        yield path.name, path.read_bytes()
        return
    if suffix != ".zip":
        return
    total = 0
    try:
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if info.is_dir() or not info.filename.lower().endswith(".json"):
                    continue
                if info.file_size > MAX_ZIP_ENTRY_BYTES:
                    continue
                total += info.file_size
                if total > MAX_TOTAL_BYTES:
                    raise ImportError("el ZIP contiene demasiados datos")
                with archive.open(info) as handle:
                    yield info.filename, handle.read(info.file_size + 1)
    except zipfile.BadZipFile as error:
        raise ImportError(f"{path.name}: ZIP inválido") from error


def parse_paths(paths: list[Path]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    files: list[dict[str, Any]] = []
    for path in paths:
        for name, data in _payloads(path):
            before = len(records)
            try:
                payload = json.loads(data.decode("utf-8-sig"))
            except (UnicodeDecodeError, ValueError) as error:
                raise ImportError(f"{name}: JSON inválido") from error
            accepted = 0
            for raw in _json_items(payload):
                record = _spotify_record(raw)
                if record is not None:
                    records.append(record)
                    accepted += 1
            files.append(
                {
                    "name": name,
                    "entries": accepted,
                    "bytes": len(data),
                }
            )
    return records, files


def _summary(records: list[dict[str, Any]], files: list[dict[str, Any]]) -> dict[str, Any]:
    total_ms = sum(int(record.get("listened_ms") or 0) for record in records)
    music = sum(1 for record in records if record.get("item_kind") == "track")
    episodes = len(records) - music
    artists: set[str] = set()
    tracks: set[str] = set()
    for record in records:
        if record.get("item_kind") != "track":
            continue
        tracks.add(f"{record.get('title_norm')}|{record.get('artists_norm')}")
        for norm, _name in record.get("artist_pairs") or []:
            artists.add(norm)
    epochs = [int(record["started_epoch"]) for record in records]
    return {
        "files": files,
        "total": len(records),
        "music": music,
        "episodes": episodes,
        "total_ms": total_ms,
        "first": stats._iso_local(min(epochs)) if epochs else None,
        "last": stats._iso_local(max(epochs)) if epochs else None,
        "unique_tracks": len(tracks),
        "unique_artists": len(artists),
    }


def scan_directory(directory: Path) -> list[Path]:
    try:
        entries = sorted(
            path
            for path in directory.iterdir()
            if path.is_file() and path.suffix.lower() in SUPPORTED
        )
    except OSError as error:
        raise ImportError("no se pudo leer la carpeta de importación") from error
    if not entries:
        raise ImportError("sube un ZIP o uno o más JSON de historial de Spotify")
    if len(entries) > MAX_FILES:
        raise ImportError("demasiados archivos en la importación")
    total = sum(path.stat().st_size for path in entries)
    if total > MAX_TOTAL_BYTES:
        raise ImportError("los archivos superan el límite de 500 MB")
    return entries


def preview(directory: Path) -> dict[str, Any]:
    records, files = parse_paths(scan_directory(directory))
    if not records:
        raise ImportError("no se encontraron escuchas de Spotify en los archivos")
    existing = stats.existing_dedup_keys()
    seen: set[str] = set()
    duplicates = 0
    new_records: list[dict[str, Any]] = []
    for record in records:
        key = record["dedup_key"]
        if key in existing or key in seen:
            duplicates += 1
            continue
        seen.add(key)
        new_records.append(record)
    summary = _summary(records, files)
    summary.update(
        {
            "importable": len(new_records),
            "duplicates": duplicates,
        }
    )
    return summary


def commit(directory: Path) -> dict[str, Any]:
    records, files = parse_paths(scan_directory(directory))
    if not records:
        raise ImportError("no se encontraron escuchas de Spotify en los archivos")
    inserted, duplicates = stats.insert_records(records)
    summary = _summary(records, files)
    summary.update(
        {
            "imported": inserted,
            "duplicates": duplicates,
        }
    )
    return summary
