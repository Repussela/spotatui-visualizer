"""Annual recap and achievements payloads for the local Spotatui history.

``recap.build`` returns a JSON-ready dictionary summarising a period (by default
the current calendar year) and ``recap.achievements`` returns the milestones
unlocked by the whole history.  Everything is plain Python data: no HTML, no
dependencies beyond the standard library and :mod:`stats`.

Design decisions
----------------
* **Periods.**  ``year`` is the current natural year in local time (1 January to
  31 December, i.e. the range ``[1 Jan, 1 Jan next year)``); ``all`` is the
  whole history; ``7d``/``30d`` cover today plus the previous 6/29 local days,
  matching :func:`stats.summary`.
* **Local buckets.**  Day, hour and month aggregates come from the ``local_*``
  columns that ``stats`` fills at ingest time, so they always agree with
  ``stats.daily`` regardless of the machine timezone.
* **Streaks.**  ``longest_streak`` is the longest run of consecutive local days
  with at least one listen *inside the period*.  ``current_streak`` is the
  habit streak anchored at ``now`` and is not truncated by the period (it is
  :func:`stats.summary`'s ``day_streak``), so a yearly recap does not lose a
  streak that started in December of the previous year.
* **New artists.**  An artist counts as new when their first track listen in
  the whole history falls inside the period.  Episodes are excluded, like the
  music charts in ``stats``.
* **On this day.**  The same month/day is looked up in up to five previous
  calendar years (``now.year - 1`` … ``now.year - 5``), independently of the
  selected period.  Tracks are deduplicated by normalised title + artists and
  episodes are ignored.
* **Caching.**  Results are memoised against a cheap fingerprint of the SQLite
  index (row count, max id, total ms, last epoch).  ``invalidate()`` drops both
  caches; callers that mutate the index out of band should call it too.
"""

from __future__ import annotations

import copy
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any

import stats

__all__ = ["achievements", "build", "invalidate"]

PERIODS = ("7d", "30d", "year", "all")
ON_THIS_DAY_YEARS = 5
HOUR_MS = 3_600_000
_CACHE_LIMIT = 32

_BUILD_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}
_ACHIEVEMENTS_CACHE: dict[tuple[Any, ...], list[dict[str, Any]]] = {}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def invalidate() -> None:
    """Drop every memoised recap and achievements payload."""
    _BUILD_CACHE.clear()
    _ACHIEVEMENTS_CACHE.clear()


def build(
    period: str = "year",
    path: str | None = None,
    now: Any = None,
) -> dict[str, Any]:
    """Return the recap payload for ``period`` as plain JSON-ready data."""
    now_local = stats._local_now(now)
    start_date, end_date = _period_dates(period, now_local)
    stats.refresh(path)
    target = _history_key(path)

    with stats._connect() as conn:
        fingerprint = _fingerprint(conn)
        key = (period, target, now_local.date().isoformat(), fingerprint)
        cached = _BUILD_CACHE.get(key)
        if cached is not None:
            result = copy.deepcopy(cached)
            result["generated_at"] = _iso_seconds(now_local)
            return result

        result = _build_payload(
            conn, period, start_date, end_date, now_local, path
        )

    _remember(_BUILD_CACHE, key, copy.deepcopy(result))
    return result


def achievements(
    path: str | None = None,
    now: Any = None,
) -> list[dict[str, Any]]:
    """Return the unlocked achievements, ordered by ``unlocked_at``."""
    now_local = stats._local_now(now)
    stats.refresh(path)
    target = _history_key(path)

    with stats._connect() as conn:
        fingerprint = _fingerprint(conn)
        key = (target, now_local.date().isoformat(), fingerprint)
        cached = _ACHIEVEMENTS_CACHE.get(key)
        if cached is not None:
            return copy.deepcopy(cached)

        result = _collect_achievements(conn, now_local.date())

    _remember(_ACHIEVEMENTS_CACHE, key, copy.deepcopy(result))
    return result


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _history_key(path: str | None) -> str:
    if path is None:
        return str(stats.history_path())
    return str(path)


def _iso_seconds(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def _remember(cache: dict[Any, Any], key: Any, value: Any) -> None:
    if len(cache) >= _CACHE_LIMIT:
        cache.clear()
    cache[key] = value


def _fingerprint(conn: sqlite3.Connection) -> tuple[int, int, int, int]:
    """Cheap signature of the index so stale caches are never served."""
    row = conn.execute(
        "SELECT COUNT(*) AS count, COALESCE(MAX(id), 0) AS max_id,"
        " COALESCE(SUM(listened_ms), 0) AS ms,"
        " COALESCE(MAX(started_epoch), 0) AS last_epoch"
        " FROM listens"
    ).fetchone()
    return (
        int(row["count"]),
        int(row["max_id"]),
        int(row["ms"]),
        int(row["last_epoch"]),
    )


def _period_dates(
    period: str, now_local: datetime
) -> tuple[date | None, date | None]:
    """Return inclusive start / exclusive end local dates, or ``(None, None)``."""
    if period not in PERIODS:
        raise ValueError(f"unsupported period: {period!r}")
    today = now_local.date()
    if period == "all":
        return None, None
    if period == "7d":
        return today - timedelta(days=6), today + timedelta(days=1)
    if period == "30d":
        return today - timedelta(days=29), today + timedelta(days=1)
    return date(today.year, 1, 1), date(today.year + 1, 1, 1)


def _clauses(
    start_date: date | None,
    end_date: date | None,
    extra: tuple[str, ...] = (),
) -> tuple[list[str], list[Any]]:
    clauses = list(extra)
    params: list[Any] = []
    if start_date is not None and end_date is not None:
        clauses.append("local_date >= ?")
        params.append(start_date.isoformat())
        clauses.append("local_date < ?")
        params.append(end_date.isoformat())
    return clauses, params


def _where(clauses: list[str]) -> str:
    if not clauses:
        return ""
    return " WHERE " + " AND ".join(clauses)


def _peak(rows: list[sqlite3.Row], key: str) -> sqlite3.Row | None:
    if not rows:
        return None
    best = rows[0]
    for row in rows[1:]:
        if int(row["plays"]) > int(best["plays"]):
            best = row
    return best


def _streak_summary(days: list[str]) -> dict[str, Any]:
    """Longest run of consecutive local days, with its start and end."""
    best: dict[str, Any] = {"days": 0, "start": None, "end": None}
    run_start: date | None = None
    run = 0
    previous: date | None = None
    for value in days:
        current = date.fromisoformat(value)
        if previous is not None and (current - previous).days == 1:
            run += 1
        else:
            run = 1
            run_start = current
        if run > best["days"]:
            best = {
                "days": run,
                "start": run_start.isoformat() if run_start else None,
                "end": current.isoformat(),
            }
        previous = current
    return best


def _on_this_day(
    conn: sqlite3.Connection, now_local: datetime
) -> list[dict[str, Any]]:
    lookups: list[tuple[int, str]] = []
    for offset in range(1, ON_THIS_DAY_YEARS + 1):
        year = now_local.year - offset
        try:
            stamp = date(year, now_local.month, now_local.day).isoformat()
        except ValueError:  # 29 February on a non-leap year
            continue
        lookups.append((year, stamp))
    if not lookups:
        return []

    placeholders = ", ".join("?" for _ in lookups)
    rows = conn.execute(
        "SELECT local_date, title, title_norm, artists_norm FROM listens"
        f" WHERE item_kind = 'track' AND local_date IN ({placeholders})"
        " ORDER BY local_date DESC, started_epoch ASC, id ASC",
        [stamp for _, stamp in lookups],
    ).fetchall()

    names = {year: [] for year, _ in lookups}
    seen = {year: set() for year, _ in lookups}
    for row in rows:
        year = int(row["local_date"][:4])
        if year not in names:
            continue
        title = (row["title"] or "").strip()
        if not title:
            continue
        identity = (row["title_norm"], row["artists_norm"])
        if identity in seen[year]:
            continue
        seen[year].add(identity)
        names[year].append(title)

    return [
        {"year": year, "tracks": names[year]}
        for year, _ in lookups
        if names[year]
    ]


def _build_payload(
    conn: sqlite3.Connection,
    period: str,
    start_date: date | None,
    end_date: date | None,
    now_local: datetime,
    path: str | None,
) -> dict[str, Any]:
    summary = stats.summary(period, path, now_local)
    clauses, params = _clauses(start_date, end_date)
    where = _where(clauses)

    totals = conn.execute(
        "SELECT COUNT(*) AS plays, COALESCE(SUM(listened_ms), 0) AS ms"
        " FROM listens" + where,
        params,
    ).fetchone()

    album_clauses, album_params = _clauses(
        start_date,
        end_date,
        ("item_kind = 'track'", "album_norm <> ''"),
    )
    unique_albums = conn.execute(
        "SELECT COUNT(DISTINCT album_norm) AS count FROM listens"
        + _where(album_clauses),
        album_params,
    ).fetchone()["count"]

    day_rows = conn.execute(
        "SELECT local_date AS day, COUNT(*) AS plays FROM listens"
        + where
        + " GROUP BY local_date ORDER BY plays DESC, day ASC LIMIT 1",
        params,
    ).fetchall()
    busiest_day_row = _peak(day_rows, "day")
    busiest_day = (
        {
            "date": busiest_day_row["day"],
            "plays": int(busiest_day_row["plays"]),
        }
        if busiest_day_row is not None
        else None
    )

    month_rows = conn.execute(
        "SELECT substr(local_date, 1, 7) AS month, COUNT(*) AS plays"
        " FROM listens"
        + where
        + " GROUP BY month ORDER BY plays DESC, month ASC LIMIT 1",
        params,
    ).fetchall()
    busiest_month_row = _peak(month_rows, "month")
    busiest_month = (
        {
            "month": busiest_month_row["month"],
            "plays": int(busiest_month_row["plays"]),
        }
        if busiest_month_row is not None
        else None
    )

    hours = summary["hours"]
    busiest_hour = None
    top_hour = max(hours) if hours else 0
    if top_hour > 0:
        busiest_hour = {"hour": hours.index(top_hour), "plays": top_hour}

    day_rows = conn.execute(
        "SELECT DISTINCT local_date AS day FROM listens"
        + where
        + " ORDER BY local_date",
        params,
    ).fetchall()
    days = [row["day"] for row in day_rows]

    new_artist_sql = (
        "SELECT la.artist_norm AS norm, MIN(l.local_date) AS first_date"
        " FROM listen_artists la JOIN listens l ON l.id = la.listen_id"
        " WHERE l.item_kind = 'track'"
        " GROUP BY la.artist_norm"
    )
    new_artist_params: list[Any] = []
    if start_date is not None and end_date is not None:
        new_artist_sql += " HAVING first_date >= ? AND first_date < ?"
        new_artist_params = [start_date.isoformat(), end_date.isoformat()]
    new_artists = conn.execute(
        "SELECT COUNT(*) AS count FROM (" + new_artist_sql + ")",
        new_artist_params,
    ).fetchone()["count"]

    return {
        "period": period,
        "generated_at": _iso_seconds(now_local),
        "total_ms": int(totals["ms"] or 0),
        "total_plays": int(totals["plays"] or 0),
        "unique_tracks": int(summary["unique_tracks"]),
        "unique_artists": int(summary["unique_artists"]),
        "unique_albums": int(unique_albums or 0),
        "top_tracks": summary["top_tracks"],
        "top_artists": summary["top_artists"],
        "top_albums": summary["top_albums"],
        "busiest_day": busiest_day,
        "busiest_hour": busiest_hour,
        "busiest_month": busiest_month,
        "longest_streak": _streak_summary(days),
        "current_streak": int(summary["day_streak"]),
        "skip_rate": summary["skip_rate"],
        "first_play": summary["first_play"],
        "last_play": summary["last_play"],
        "new_artists": int(new_artists or 0),
        "on_this_day": _on_this_day(conn, now_local),
    }


# ---------------------------------------------------------------------------
# Achievements
# ---------------------------------------------------------------------------

_PLAYS = (100, 1000, 10000)
_ARTISTS = (10, 50, 100)
_STREAKS = (7, 30)
_HOURS = (10, 100, 1000)

_TEXT: dict[str, tuple[str, str]] = {
    "first_listen": ("Primera escucha", "Has guardado tu primera escucha."),
    "plays_100": ("100 escuchas", "Has alcanzado las 100 escuchas."),
    "plays_1000": ("1 000 escuchas", "Has alcanzado las 1 000 escuchas."),
    "plays_10000": ("10 000 escuchas", "Has alcanzado las 10 000 escuchas."),
    "artists_10": ("10 artistas", "Has escuchado a 10 artistas distintos."),
    "artists_50": ("50 artistas", "Has escuchado a 50 artistas distintos."),
    "artists_100": ("100 artistas", "Has escuchado a 100 artistas distintos."),
    "streak_7": ("Racha de 7 días", "7 días seguidos con al menos una escucha."),
    "streak_30": ("Racha de 30 días", "30 días seguidos con al menos una escucha."),
    "hours_10": ("10 horas", "Has escuchado 10 horas de audio."),
    "hours_100": ("100 horas", "Has escuchado 100 horas de audio."),
    "hours_1000": ("1 000 horas", "Has escuchado 1 000 horas de audio."),
    "new_artist_today": (
        "Artista nuevo hoy",
        "Has escuchado por primera vez a un artista hoy.",
    ),
}


def _entry(achievement_id: str, unlocked_at: str | None) -> dict[str, Any]:
    title, description = _TEXT[achievement_id]
    return {
        "id": achievement_id,
        "title": title,
        "description": description,
        "unlocked_at": unlocked_at,
    }


def _nth_listen_date(conn: sqlite3.Connection, n: int) -> str | None:
    row = conn.execute(
        "SELECT local_date FROM listens"
        " ORDER BY started_epoch ASC, id ASC LIMIT 1 OFFSET ?",
        (n - 1,),
    ).fetchone()
    return row["local_date"] if row is not None else None


def _hours_unlock(conn: sqlite3.Connection, hours: int) -> str | None:
    row = conn.execute(
        "SELECT local_date FROM ("
        " SELECT local_date, started_epoch, id,"
        " SUM(listened_ms) OVER ("
        " ORDER BY started_epoch ASC, id ASC"
        " ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative"
        " FROM listens)"
        " WHERE cumulative >= ?"
        " ORDER BY started_epoch ASC, id ASC LIMIT 1",
        (hours * HOUR_MS,),
    ).fetchone()
    return row["local_date"] if row is not None else None


def _streak_unlock(days: list[date], length: int) -> str | None:
    run_start: date | None = None
    run = 0
    previous: date | None = None
    for current in days:
        if previous is not None and (current - previous).days == 1:
            run += 1
        else:
            run = 1
            run_start = current
        if run >= length and run_start is not None:
            return (run_start + timedelta(days=length - 1)).isoformat()
        previous = current
    return None


def _collect_achievements(
    conn: sqlite3.Connection, today: date
) -> list[dict[str, Any]]:
    total = conn.execute("SELECT COUNT(*) AS count FROM listens").fetchone()["count"]
    total = int(total or 0)
    found: list[dict[str, Any]] = []

    first_date = _nth_listen_date(conn, 1) if total else None
    if first_date is not None:
        found.append(_entry("first_listen", first_date))

    for threshold in _PLAYS:
        if total >= threshold:
            found.append(
                _entry(f"plays_{threshold}", _nth_listen_date(conn, threshold))
            )

    artist_rows = conn.execute(
        "SELECT la.artist_norm AS norm, MIN(l.local_date) AS first_date"
        " FROM listen_artists la JOIN listens l ON l.id = la.listen_id"
        " WHERE l.item_kind = 'track'"
        " GROUP BY la.artist_norm"
        " ORDER BY first_date ASC, la.artist_norm ASC"
    ).fetchall()
    for threshold in _ARTISTS:
        if len(artist_rows) >= threshold:
            found.append(
                _entry(f"artists_{threshold}", artist_rows[threshold - 1]["first_date"])
            )

    day_rows = conn.execute(
        "SELECT DISTINCT local_date AS day FROM listens ORDER BY local_date"
    ).fetchall()
    days = [date.fromisoformat(row["day"]) for row in day_rows]
    for threshold in _STREAKS:
        unlocked = _streak_unlock(days, threshold)
        if unlocked is not None:
            found.append(_entry(f"streak_{threshold}", unlocked))

    for threshold in _HOURS:
        unlocked = _hours_unlock(conn, threshold)
        if unlocked is not None:
            found.append(_entry(f"hours_{threshold}", unlocked))

    discovered_today = conn.execute(
        "SELECT COUNT(*) AS count FROM ("
        " SELECT la.artist_norm AS norm, MIN(l.local_date) AS first_date"
        " FROM listen_artists la JOIN listens l ON l.id = la.listen_id"
        " WHERE l.item_kind = 'track'"
        " GROUP BY la.artist_norm"
        ") WHERE first_date = ?",
        (today.isoformat(),),
    ).fetchone()["count"]
    if int(discovered_today or 0) > 0:
        found.append(_entry("new_artist_today", today.isoformat()))

    found.sort(
        key=lambda item: (
            item["unlocked_at"] is None,
            item["unlocked_at"] or "",
            item["id"],
        )
    )
    return found
