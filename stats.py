"""Incremental statistics index for the local Spotatui listen history.

Spotatui appends one JSON object per listen to ``listens.jsonl``.  This module
keeps a SQLite mirror of that file so the visualizer can answer aggregate
questions without parsing the entire history on every request.  It has no
dependencies beyond the standard library.

Design decisions
----------------
* **Incremental reads.**  The byte offset, size, mtime and inode of the last
  successful pass are stored in the ``sources`` table; only appended bytes are
  parsed.  A trailing line without a newline is ingested when it is already a
  complete record, and held back while it is still an incomplete JSON object.
  Newline-terminated lines that cannot be decoded or parsed are skipped.
* **Deduplication.**  Every row gets a unique ``dedup_key`` built from the
  item URI (when present) or the accent/case-insensitive title plus sorted
  normalized artists, then the start timestamp rounded to a second and
  ``listened_ms``.  Re-reading a file is therefore safe.
* **Episodes.**  Episodes count towards total time, play counts, the hour and
  weekday histograms and the daily series, but they are excluded from the
  music charts (``top_tracks``, ``top_artists``, ``top_albums``),
  ``unique_tracks``, ``unique_artists`` and ``skip_rate``.
* **Timezone.**  ``started_at``/``ended_at`` are UTC.  Local date, hour and
  weekday are computed at ingest time using the machine's current timezone;
  ``daily`` and the summaries use those local buckets.
* **Play counts.**  ``hours`` and ``weekdays`` hold play counts (not
  milliseconds); ``daily`` returns both ``ms`` and ``plays``.
* **Streaks.**  A day streak is a run of consecutive local days with at least
  one listen.  ``day_streak`` counts backwards from today (or yesterday, so a
  streak is not lost before the first listen of the day); ``max_streak`` is
  the longest run in the whole history.  Neither is limited by ``period``.
* **Output shapes.**  ``first_play``/``last_play`` are local ISO-8601 strings
  with offset.  Chart entries are ``{name, artists, plays, ms}``; entries in
  ``top_artists`` carry an empty ``artists`` list.
"""

from __future__ import annotations

import json
import os
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

PERIODS = ("7d", "30d", "month", "year", "all")
TOP_LIMIT = 10
SKIP_RATIO = 0.5  # listened < 50% of the duration counts as a skip
READ_CHUNK = 1024 * 1024

_SCHEMA = """
CREATE TABLE IF NOT EXISTS listens (
    id INTEGER PRIMARY KEY,
    dedup_key TEXT NOT NULL UNIQUE,
    started_epoch INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    ended_epoch INTEGER,
    ended_at TEXT,
    listened_ms INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    qualified INTEGER NOT NULL DEFAULT 0,
    title TEXT NOT NULL DEFAULT '',
    title_norm TEXT NOT NULL DEFAULT '',
    artists TEXT NOT NULL DEFAULT '[]',
    artists_norm TEXT NOT NULL DEFAULT '',
    album TEXT NOT NULL DEFAULT '',
    album_norm TEXT NOT NULL DEFAULT '',
    item_kind TEXT NOT NULL DEFAULT 'track',
    item_id TEXT NOT NULL DEFAULT '',
    item_uri TEXT NOT NULL DEFAULT '',
    context_uri TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    local_date TEXT NOT NULL,
    local_hour INTEGER NOT NULL,
    local_weekday INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_listens_started ON listens(started_epoch);
CREATE INDEX IF NOT EXISTS idx_listens_artist ON listens(artists_norm);
CREATE INDEX IF NOT EXISTS idx_listens_date ON listens(local_date);
CREATE INDEX IF NOT EXISTS idx_listens_kind ON listens(item_kind);

CREATE TABLE IF NOT EXISTS listen_artists (
    listen_id INTEGER NOT NULL REFERENCES listens(id) ON DELETE CASCADE,
    artist_norm TEXT NOT NULL,
    artist_name TEXT NOT NULL,
    PRIMARY KEY (listen_id, artist_norm)
);
CREATE INDEX IF NOT EXISTS idx_listen_artists_norm
    ON listen_artists(artist_norm);

CREATE TABLE IF NOT EXISTS artists (
    artist_norm TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sources (
    path TEXT PRIMARY KEY,
    offset INTEGER NOT NULL DEFAULT 0,
    size INTEGER NOT NULL DEFAULT 0,
    mtime_ns INTEGER NOT NULL DEFAULT 0,
    inode INTEGER NOT NULL DEFAULT 0
);
"""

_INSERT_LISTEN = """
INSERT OR IGNORE INTO listens (
    dedup_key, started_epoch, started_at, ended_epoch, ended_at,
    listened_ms, duration_ms, qualified, title, title_norm, artists,
    artists_norm, album, album_norm, item_kind, item_id, item_uri,
    context_uri, source, local_date, local_hour, local_weekday
) VALUES (
    :dedup_key, :started_epoch, :started_at, :ended_epoch, :ended_at,
    :listened_ms, :duration_ms, :qualified, :title, :title_norm, :artists,
    :artists_norm, :album, :album_norm, :item_kind, :item_id, :item_uri,
    :context_uri, :source, :local_date, :local_hour, :local_weekday
)
"""


# ---------------------------------------------------------------------------
# Paths and normalization
# ---------------------------------------------------------------------------


def history_path() -> Path:
    """Return the default Spotatui history file, honouring XDG_STATE_HOME."""
    base = os.environ.get("XDG_STATE_HOME") or ""
    if base and Path(base).is_absolute():
        root = Path(base)
    else:
        root = Path.home() / ".local" / "state"
    return root / "spotatui" / "history" / "listens.jsonl"


def db_path() -> Path:
    """Return the SQLite index path, honouring XDG_CACHE_HOME."""
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "spotatui-visualizer" / "stats.sqlite"


def normalize_artist(value: str) -> str:
    """Lowercase, strip accents and collapse whitespace."""
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.lower().split())


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15.0)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript(_SCHEMA)
        yield conn
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _as_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return int(value)
    try:
        return int(round(float(value)))
    except (TypeError, ValueError):
        return default


def _as_bool(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", "on")
    return bool(value)


def _as_text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _artists_of(raw: Any) -> list[str]:
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple)):
        return []
    artists: list[str] = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            artists.append(item.strip())
    return artists


def _record(raw: Any) -> dict[str, Any] | None:
    """Turn one decoded JSON object into a row dict, or None if unusable."""
    if not isinstance(raw, dict):
        return None
    started = _parse_timestamp(raw.get("started_at"))
    if started is None:
        return None

    ended = _parse_timestamp(raw.get("ended_at"))
    started_epoch = int(round(started.timestamp()))
    listened_ms = max(0, _as_int(raw.get("listened_ms")))
    duration_ms = max(0, _as_int(raw.get("duration_ms")))

    title = _as_text(raw.get("title"))
    album = _as_text(raw.get("album"))
    item_uri = _as_text(raw.get("item_uri"))
    item_kind = _as_text(raw.get("item_kind")).lower()
    if item_kind not in ("track", "episode"):
        item_kind = "track"

    artists = _artists_of(raw.get("artists"))
    pairs: list[tuple[str, str]] = []
    for name in artists:
        norm = normalize_artist(name)
        if norm and all(norm != existing for existing, _ in pairs):
            pairs.append((norm, name))
    artist_norms = sorted(norm for norm, _ in pairs)
    artists_norm = "|".join(artist_norms)

    local = started.astimezone()
    title_norm = normalize_artist(title)
    identity = item_uri or f"{title_norm}|{artists_norm}"
    dedup_key = f"{identity}\x1f{started_epoch}\x1f{listened_ms}"

    return {
        "dedup_key": dedup_key,
        "started_epoch": started_epoch,
        "started_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ended_epoch": int(round(ended.timestamp())) if ended else None,
        "ended_at": ended.strftime("%Y-%m-%dT%H:%M:%SZ") if ended else None,
        "listened_ms": listened_ms,
        "duration_ms": duration_ms,
        "qualified": 1 if _as_bool(raw.get("qualified")) else 0,
        "title": title,
        "title_norm": title_norm,
        "artists": json.dumps(artists, ensure_ascii=False),
        "artists_norm": artists_norm,
        "album": album,
        "album_norm": normalize_artist(album),
        "item_kind": item_kind,
        "item_id": _as_text(raw.get("item_id")),
        "item_uri": item_uri,
        "context_uri": _as_text(raw.get("context_uri")),
        "source": _as_text(raw.get("source")),
        "local_date": local.date().isoformat(),
        "local_hour": local.hour,
        "local_weekday": local.weekday(),
        "artist_pairs": pairs,
    }


def _decode_line(line: bytes) -> dict[str, Any] | None:
    try:
        text = line.decode("utf-8").strip()
    except UnicodeDecodeError:
        return None
    if not text:
        return None
    try:
        raw = json.loads(text)
    except ValueError:
        return None
    return _record(raw)


# ---------------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------------


def _insert(conn: sqlite3.Connection, record: dict[str, Any]) -> int:
    pairs = record.pop("artist_pairs")
    cursor = conn.execute(_INSERT_LISTEN, record)
    if cursor.rowcount != 1:
        return 0
    listen_id = cursor.lastrowid
    for norm, name in pairs:
        conn.execute(
            "INSERT OR IGNORE INTO listen_artists"
            " (listen_id, artist_norm, artist_name) VALUES (?, ?, ?)",
            (listen_id, norm, name),
        )
        conn.execute(
            "INSERT OR IGNORE INTO artists (artist_norm, name) VALUES (?, ?)",
            (norm, name),
        )
    return 1


def refresh(path: str | Path | None = None) -> int:
    """Index appended history rows and return how many new rows were added."""
    target = Path(path) if path is not None else history_path()
    try:
        stat = target.stat()
    except OSError:
        return 0
    if not target.is_file():
        return 0

    key = str(target)
    with _connect() as conn:
        try:
            row = conn.execute(
                "SELECT offset, size, mtime_ns, inode FROM sources WHERE path = ?",
                (key,),
            ).fetchone()
            offset = 0
            if row is not None:
                offset = int(row["offset"] or 0)
                same_inode = int(row["inode"] or 0) == stat.st_ino
                if not same_inode or stat.st_size < offset:
                    offset = 0  # rotated or truncated: re-read; dedup protects us
                elif (
                    stat.st_size == offset
                    and int(row["mtime_ns"] or 0) == stat.st_mtime_ns
                ):
                    return 0

            inserted = 0
            consumed = offset
            with target.open("rb") as handle:
                handle.seek(offset)
                buffer = b""
                while True:
                    chunk = handle.read(READ_CHUNK)
                    if not chunk:
                        break
                    buffer += chunk
                    while True:
                        newline = buffer.find(b"\n")
                        if newline < 0:
                            break
                        line = buffer[:newline]
                        buffer = buffer[newline + 1 :]
                        consumed += newline + 1
                        record = _decode_line(line)
                        if record is not None:
                            inserted += _insert(conn, record)
                if buffer:
                    record = _decode_line(buffer)
                    if record is not None:
                        # A complete record without a trailing newline.
                        inserted += _insert(conn, record)
                        consumed += len(buffer)
                    elif not buffer.strip():
                        consumed += len(buffer)
                final = os.fstat(handle.fileno())

            conn.execute(
                "INSERT INTO sources (path, offset, size, mtime_ns, inode)"
                " VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT(path) DO UPDATE SET"
                " offset = excluded.offset, size = excluded.size,"
                " mtime_ns = excluded.mtime_ns, inode = excluded.inode",
                (key, consumed, final.st_size, final.st_mtime_ns, final.st_ino),
            )
            conn.commit()
            return inserted
        except BaseException:
            conn.rollback()
            raise


def existing_dedup_keys() -> set[str]:
    """Return every dedup key already indexed (used by the import preview)."""
    with _connect() as conn:
        rows = conn.execute("SELECT dedup_key FROM listens").fetchall()
    return {str(row["dedup_key"]) for row in rows}


def insert_records(records: list[dict[str, Any]]) -> tuple[int, int]:
    """Insert already-normalised records. Returns (inserted, duplicates)."""
    inserted = 0
    with _connect() as conn:
        try:
            for record in records:
                inserted += _insert(conn, dict(record))
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
    return inserted, max(0, len(records) - inserted)


def heatmap(days: int = 365, path: str | Path | None = None, now: Any = None) -> dict[str, Any]:
    """Return a day-by-day heatmap ending today, with gaps filled with zeros."""
    refresh(path)
    now_local = _local_now(now)
    end = now_local.date()
    days = max(7, min(730, int(days or 365)))
    start = end - timedelta(days=days - 1)
    with _connect() as conn:
        rows = conn.execute(
            "SELECT local_date AS day, COALESCE(SUM(listened_ms), 0) AS ms,"
            " COUNT(*) AS plays FROM listens"
            " WHERE local_date >= ? AND local_date <= ?"
            " GROUP BY local_date ORDER BY local_date",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
    counts = {
        row["day"]: (int(row["ms"] or 0), int(row["plays"] or 0))
        for row in rows
    }
    series: list[dict[str, Any]] = []
    cursor = start
    while cursor <= end:
        key = cursor.isoformat()
        ms, plays = counts.get(key, (0, 0))
        series.append({"date": key, "ms": ms, "plays": plays})
        cursor += timedelta(days=1)
    max_ms = max((item["ms"] for item in series), default=0)
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "days": series,
        "max_ms": max_ms,
        "total_ms": sum(item["ms"] for item in series),
    }

# ---------------------------------------------------------------------------
# Periods and time helpers
# ---------------------------------------------------------------------------


def _local_now(now: Any = None) -> datetime:
    if now is None:
        return datetime.now().astimezone()
    if isinstance(now, datetime):
        if now.tzinfo is None:
            return now.astimezone()
        return now.astimezone()
    if isinstance(now, (int, float)) and not isinstance(now, bool):
        return datetime.fromtimestamp(float(now), timezone.utc).astimezone()
    if isinstance(now, str):
        parsed = _parse_timestamp(now)
        if parsed is None:
            raise ValueError(f"invalid now: {now!r}")
        return parsed.astimezone()
    raise TypeError("now must be a datetime, epoch or ISO string")


def _period_bounds(
    period: str, now_local: datetime
) -> tuple[int | None, int | None, date | None, date | None]:
    if period not in PERIODS:
        raise ValueError(f"unsupported period: {period!r}")
    today = now_local.date()
    if period == "all":
        return None, None, None, None

    if period == "7d":
        start_date = today - timedelta(days=6)
        end_date = today + timedelta(days=1)
    elif period == "30d":
        start_date = today - timedelta(days=29)
        end_date = today + timedelta(days=1)
    elif period == "month":
        start_date = date(today.year, today.month, 1)
        if today.month == 12:
            end_date = date(today.year + 1, 1, 1)
        else:
            end_date = date(today.year, today.month + 1, 1)
    else:  # year
        start_date = date(today.year, 1, 1)
        end_date = date(today.year + 1, 1, 1)

    start = datetime.combine(start_date, time.min).astimezone()
    end = datetime.combine(end_date, time.min).astimezone()
    return int(start.timestamp()), int(end.timestamp()), start_date, end_date


def _filters(
    start_epoch: int | None,
    end_epoch: int | None,
    extra: tuple[str, ...] = (),
    prefix: str = "",
) -> tuple[str, list[Any]]:
    clauses = list(extra)
    params: list[Any] = []
    if start_epoch is not None:
        clauses.append(f"{prefix}started_epoch >= ?")
        params.append(start_epoch)
    if end_epoch is not None:
        clauses.append(f"{prefix}started_epoch < ?")
        params.append(end_epoch)
    if not clauses:
        return "", params
    return " WHERE " + " AND ".join(clauses), params


def _iso_local(epoch: int | None) -> str | None:
    if epoch is None:
        return None
    return datetime.fromtimestamp(epoch, timezone.utc).astimezone().isoformat(
        timespec="seconds"
    )


def _streaks(dates: set[date], today: date) -> tuple[int, int]:
    if not dates:
        return 0, 0
    ordered = sorted(dates)
    max_streak = 1
    run = 1
    for previous, current in zip(ordered, ordered[1:]):
        if (current - previous).days == 1:
            run += 1
            max_streak = max(max_streak, run)
        else:
            run = 1

    cursor = today if today in dates else today - timedelta(days=1)
    day_streak = 0
    while cursor in dates:
        day_streak += 1
        cursor -= timedelta(days=1)
    return day_streak, max_streak


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------


def _chart_rows(rows: list[sqlite3.Row], with_artists: bool) -> list[dict[str, Any]]:
    chart: list[dict[str, Any]] = []
    for row in rows:
        if with_artists:
            try:
                artists = json.loads(row["artists"] or "[]")
            except ValueError:
                artists = []
            if not isinstance(artists, list):
                artists = []
        else:
            artists = []
        chart.append(
            {
                "name": row["name"],
                "artists": artists,
                "plays": int(row["plays"] or 0),
                "ms": int(row["ms"] or 0),
            }
        )
    return chart


def summary(period: str, path: str | Path | None = None, now: Any = None) -> dict:
    """Return aggregate statistics for ``period``.

    ``7d``/``30d`` cover today and the previous 6/29 local days, ``month`` and
    ``year`` the current calendar month/year, and ``all`` the whole history.
    ``now`` may be a datetime, epoch or ISO string (defaults to now).
    """
    refresh(path)
    now_local = _local_now(now)
    start_epoch, end_epoch, _, _ = _period_bounds(period, now_local)
    where, params = _filters(start_epoch, end_epoch)
    music_where, music_params = _filters(
        start_epoch, end_epoch, ("item_kind = 'track'",)
    )

    with _connect() as conn:
        totals = conn.execute(
            "SELECT COUNT(*) AS plays,"
            " COALESCE(SUM(listened_ms), 0) AS ms,"
            " COALESCE(SUM(qualified), 0) AS qualified,"
            " MIN(started_epoch) AS first_play,"
            " MAX(started_epoch) AS last_play"
            " FROM listens" + where,
            params,
        ).fetchone()

        unique_tracks = conn.execute(
            "SELECT COUNT(*) AS count FROM ("
            " SELECT 1 FROM listens" + music_where
            + " GROUP BY title_norm, artists_norm)",
            music_params,
        ).fetchone()["count"]

        joined_where, joined_params = _filters(
            start_epoch, end_epoch, ("l.item_kind = 'track'",), prefix="l."
        )
        unique_artists = conn.execute(
            "SELECT COUNT(DISTINCT la.artist_norm) AS count"
            " FROM listen_artists la JOIN listens l ON l.id = la.listen_id"
            + joined_where,
            joined_params,
        ).fetchone()["count"]

        skip_row = conn.execute(
            "SELECT COUNT(*) AS total,"
            " COALESCE(SUM(CASE WHEN duration_ms > 0"
            f" AND listened_ms < duration_ms * {SKIP_RATIO} THEN 1 ELSE 0 END), 0)"
            " AS skipped FROM listens" + music_where,
            music_params,
        ).fetchone()

        top_tracks = _chart_rows(
            conn.execute(
                "SELECT title AS name, artists, COUNT(*) AS plays,"
                " COALESCE(SUM(listened_ms), 0) AS ms"
                " FROM listens" + music_where
                + " GROUP BY title_norm, artists_norm"
                " ORDER BY ms DESC, plays DESC, name COLLATE NOCASE ASC"
                " LIMIT ?",
                [*music_params, TOP_LIMIT],
            ).fetchall(),
            True,
        )

        album_where, album_params = _filters(
            start_epoch, end_epoch, ("item_kind = 'track'", "album_norm <> ''")
        )
        top_albums = _chart_rows(
            conn.execute(
                "SELECT album AS name, artists, COUNT(*) AS plays,"
                " COALESCE(SUM(listened_ms), 0) AS ms"
                " FROM listens" + album_where
                + " GROUP BY album_norm"
                " ORDER BY ms DESC, plays DESC, name COLLATE NOCASE ASC"
                " LIMIT ?",
                [*album_params, TOP_LIMIT],
            ).fetchall(),
            True,
        )

        artist_where, artist_params = joined_where, joined_params
        top_artists = _chart_rows(
            conn.execute(
                "SELECT a.name AS name, COUNT(*) AS plays,"
                " COALESCE(SUM(l.listened_ms), 0) AS ms"
                " FROM listen_artists la"
                " JOIN listens l ON l.id = la.listen_id"
                " JOIN artists a ON a.artist_norm = la.artist_norm"
                + artist_where
                + " GROUP BY la.artist_norm"
                " ORDER BY ms DESC, plays DESC, name COLLATE NOCASE ASC"
                " LIMIT ?",
                [*artist_params, TOP_LIMIT],
            ).fetchall(),
            False,
        )

        hour_rows = conn.execute(
            "SELECT local_hour AS bucket, COUNT(*) AS plays FROM listens"
            + where
            + " GROUP BY local_hour",
            params,
        ).fetchall()
        weekday_rows = conn.execute(
            "SELECT local_weekday AS bucket, COUNT(*) AS plays FROM listens"
            + where
            + " GROUP BY local_weekday",
            params,
        ).fetchall()

        day_rows = conn.execute(
            "SELECT DISTINCT local_date FROM listens"
        ).fetchall()

    hours = [0] * 24
    for row in hour_rows:
        hours[int(row["bucket"])] = int(row["plays"])
    weekdays = [0] * 7
    for row in weekday_rows:
        weekdays[int(row["bucket"])] = int(row["plays"])

    known_days = {date.fromisoformat(row["local_date"]) for row in day_rows}
    day_streak, max_streak = _streaks(known_days, now_local.date())

    skip_rate = 0.0
    if skip_row["total"]:
        skip_rate = round(int(skip_row["skipped"]) / int(skip_row["total"]), 4)

    return {
        "total_ms": int(totals["ms"] or 0),
        "qualified_count": int(totals["qualified"] or 0),
        "unique_tracks": int(unique_tracks or 0),
        "unique_artists": int(unique_artists or 0),
        "top_tracks": top_tracks,
        "top_artists": top_artists,
        "top_albums": top_albums,
        "hours": hours,
        "weekdays": weekdays,
        "day_streak": day_streak,
        "max_streak": max_streak,
        "skip_rate": skip_rate,
        "first_play": _iso_local(totals["first_play"]),
        "last_play": _iso_local(totals["last_play"]),
    }


def daily(
    period: str,
    path: str | Path | None = None,
    now: Any = None,
) -> list[dict[str, Any]]:
    """Return ``[{date, ms, plays}]`` in local time, gaps filled with zeros."""
    refresh(path)
    now_local = _local_now(now)
    start_epoch, end_epoch, start_date, _ = _period_bounds(period, now_local)
    where, params = _filters(start_epoch, end_epoch)

    with _connect() as conn:
        rows = conn.execute(
            "SELECT local_date AS day, COALESCE(SUM(listened_ms), 0) AS ms,"
            " COUNT(*) AS plays FROM listens"
            + where
            + " GROUP BY local_date ORDER BY local_date",
            params,
        ).fetchall()

    counts = {
        row["day"]: (int(row["ms"] or 0), int(row["plays"] or 0)) for row in rows
    }
    if period == "all":
        if not counts:
            return []
        first = date.fromisoformat(min(counts))
        last = date.fromisoformat(max(counts))
    else:
        first = start_date
        last = now_local.date()
        if counts:
            last = max(last, date.fromisoformat(max(counts)))

    series: list[dict[str, Any]] = []
    cursor = first
    while cursor <= last:
        key = cursor.isoformat()
        ms, plays = counts.get(key, (0, 0))
        series.append({"date": key, "ms": ms, "plays": plays})
        cursor += timedelta(days=1)
    return series
