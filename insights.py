"""Extra listening insights and local recommendations.

Built on top of ``stats.py``'s SQLite index. Everything is local: no account,
no external recommendation service. The sections are intentionally simple and
explainable:

* **Contexts** — which albums/playlists are played most (``context_uri``).
* **Sources** — Spotify context/raw list, external device, Apple Music.
* **Completion** — how much of each track is actually heard.
* **Rediscover** — tracks you played often but not recently.
* **Deep cuts** — tracks by artists you like that you only heard once.
* **New artists** — artists first heard in the period.
* **Together** — pairs of artists that appear in the same contexts.
"""

from __future__ import annotations

import json
from typing import Any

import stats

REDISCOVER_DAYS = 14
TOGETHER_LIMIT = 8
LIST_LIMIT = 8

SOURCE_LABELS = {
    "native_context": "Spotify · contexto",
    "native_raw_list": "Spotify · lista",
    "external_device": "Dispositivo externo",
    "apple_music": "Apple Music",
}


def _context_label(uri: str, album: str, names: dict[str, str] | None = None) -> str:
    if not uri:
        return ""
    if names and uri in names:
        return names[uri]
    if uri.startswith("spotify:album:") and album:
        return album
    kind, _, identifier = uri.rpartition(":")
    label = {
        "spotify:album": "Álbum",
        "spotify:playlist": "Playlist",
        "spotify:artist": "Artista",
        "spotify:show": "Podcast",
    }.get(kind)
    short = identifier[:8]
    if label:
        return f"{label} {short}"
    if uri.startswith("spotify:"):
        return f"Spotify {short}"
    return uri[:40]



def overview(
    period: str = "30d",
    now: Any = None,
    names: dict[str, str] | None = None,
    images: dict[str, str] | None = None,
) -> dict[str, Any]:
    now_local = stats._local_now(now)
    start, end, _start_date, _end_date = stats._period_bounds(period, now_local)

    with stats._connect() as conn:
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_insights_context ON listens(context_uri)"
        )
        where, params = stats._filters(start, end)

        context_rows = conn.execute(
            "SELECT context_uri, MAX(album) AS album, COUNT(*) AS plays,"
            " COALESCE(SUM(listened_ms), 0) AS ms, MAX(started_epoch) AS last"
            " FROM listens"
            + where
            + (" AND " if where else " WHERE ")
            + "item_kind = 'track' AND context_uri <> ''"
            + " GROUP BY context_uri ORDER BY ms DESC, plays DESC LIMIT ?",
            [*params, LIST_LIMIT],
        ).fetchall()

        source_rows = conn.execute(
            "SELECT source, COUNT(*) AS plays, COALESCE(SUM(listened_ms), 0) AS ms"
            " FROM listens"
            + where
            + " GROUP BY source ORDER BY ms DESC",
            params,
        ).fetchall()

        completion = conn.execute(
            "SELECT"
            " COALESCE(AVG(CASE WHEN duration_ms > 0 THEN"
            "   MIN(listened_ms * 1.0 / duration_ms, 1.0) END), 0) AS average,"
            " COALESCE(SUM(CASE WHEN duration_ms > 0 AND listened_ms >= duration_ms * 0.9"
            "   THEN 1 ELSE 0 END), 0) AS finished,"
            " COALESCE(SUM(CASE WHEN duration_ms > 0 THEN 1 ELSE 0 END), 0) AS measured"
            " FROM listens"
            + where
            + (" AND " if where else " WHERE ")
            + "item_kind = 'track'",
            params,
        ).fetchone()

        artist_rows = conn.execute(
            "SELECT a.name AS name, la.artist_norm AS artist_norm, COUNT(*) AS plays,"
            " COALESCE(SUM(l.listened_ms), 0) AS ms,"
            " MIN(l.started_epoch) AS first, MAX(l.started_epoch) AS last,"
            " COALESCE(SUM(CASE WHEN l.duration_ms > 0"
            "   AND l.listened_ms < l.duration_ms * 0.5 THEN 1 ELSE 0 END), 0) AS skipped,"
            " COALESCE(SUM(CASE WHEN l.duration_ms > 0 THEN 1 ELSE 0 END), 0) AS measured"
            " FROM listen_artists la"
            " JOIN listens l ON l.id = la.listen_id"
            " JOIN artists a ON a.artist_norm = la.artist_norm"
            + where.replace("started_epoch", "l.started_epoch").replace("local_", "l.local_")
            + (" AND " if where else " WHERE ")
            + "l.item_kind = 'track'"
            + " GROUP BY la.artist_norm ORDER BY ms DESC, plays DESC LIMIT ?",
            [*params, LIST_LIMIT],
        ).fetchall()

        album_rows = conn.execute(
            "SELECT la.artist_norm AS artist_norm, l.album AS album,"
            " COALESCE(SUM(l.listened_ms), 0) AS ms"
            " FROM listen_artists la"
            " JOIN listens l ON l.id = la.listen_id"
            + where.replace("started_epoch", "l.started_epoch").replace("local_", "l.local_")
            + (" AND " if where else " WHERE ")
            + "l.item_kind = 'track' AND l.album <> ''"
            + " GROUP BY la.artist_norm, l.album ORDER BY ms DESC",
            params,
        ).fetchall()

        context_total = conn.execute(
            "SELECT COUNT(DISTINCT context_uri) AS total FROM listens"
            + where
            + (" AND " if where else " WHERE ")
            + "item_kind = 'track' AND context_uri <> ''",
            params,
        ).fetchone()

    contexts = [
        {
            "uri": row["context_uri"],
            "label": _context_label(row["context_uri"], row["album"] or "", names),
            "image_url": (images or {}).get(row["context_uri"]) or None,
            "plays": int(row["plays"]),
            "ms": int(row["ms"]),
            "last_played": stats._iso_local(row["last"]),
        }
        for row in context_rows
    ]
    top_album: dict[str, str] = {}
    for row in album_rows:
        top_album.setdefault(row["artist_norm"], row["album"])
    artists = []
    for row in artist_rows:
        measured = int(row["measured"] or 0)
        skipped = int(row["skipped"] or 0)
        artists.append(
            {
                "name": row["name"],
                "plays": int(row["plays"]),
                "ms": int(row["ms"]),
                "first_played": stats._iso_local(row["first"]),
                "last_played": stats._iso_local(row["last"]),
                "skip_rate": round(skipped / measured, 3) if measured else 0.0,
                "top_album": top_album.get(row["artist_norm"]) or None,
            }
        )
    sources = [
        {
            "source": row["source"] or "desconocida",
            "label": SOURCE_LABELS.get(row["source"], row["source"] or "Desconocida"),
            "plays": int(row["plays"]),
            "ms": int(row["ms"]),
        }
        for row in source_rows
    ]
    measured = int(completion["measured"] or 0)
    finished = int(completion["finished"] or 0)
    return {
        "period": period,
        "contexts": contexts,
        "context_total": int(context_total["total"] or 0),
        "artists": artists,
        "sources": sources,
        "completion": {
            "average": round(float(completion["average"] or 0), 3),
            "finished_ratio": round(finished / measured, 3) if measured else 0.0,
            "measured": measured,
        },
    }


def recommendations(period: str = "30d", now: Any = None) -> dict[str, Any]:
    now_local = stats._local_now(now)
    start, end, _start_date, _end_date = stats._period_bounds(period, now_local)
    now_epoch = int(now_local.timestamp())

    with stats._connect() as conn:
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_insights_context ON listens(context_uri)"
        )
        where, params = stats._filters(start, end)

        # Rediscover is intentionally all-time: a track you loved months ago
        # belongs here even when the selected period does not include it. With a
        # young history the 14-day window can be empty, so it relaxes.
        rediscover = []
        rediscover_days = None
        for window_days in (REDISCOVER_DAYS, 7, 3, 1):
            cutoff = now_epoch - window_days * 86400
            rows = conn.execute(
                "SELECT title, artists, COUNT(*) AS plays,"
                " COALESCE(SUM(listened_ms), 0) AS ms, MAX(started_epoch) AS last"
                " FROM listens"
                " WHERE item_kind = 'track'"
                " GROUP BY title_norm, artists_norm"
                " HAVING plays >= 2 AND last < ?"
                " ORDER BY plays DESC, last ASC LIMIT ?",
                [cutoff, LIST_LIMIT],
            ).fetchall()
            if rows:
                rediscover = rows
                rediscover_days = window_days
                break

        deep_cuts = conn.execute(
            "SELECT title, artists, MIN(started_epoch) AS first,"
            " MAX(started_epoch) AS last"
            " FROM listens"
            + where
            + (" AND " if where else " WHERE ")
            + "item_kind = 'track'"
            + " GROUP BY title_norm, artists_norm"
            + " HAVING COUNT(*) = 1 AND SUM(listened_ms) >= 60000"
            + " ORDER BY last DESC LIMIT ?",
            [*params, LIST_LIMIT],
        ).fetchall()

        new_artists = conn.execute(
            "SELECT a.name AS name, COUNT(*) AS plays, MIN(l.started_epoch) AS first"
            " FROM listen_artists la"
            " JOIN listens l ON l.id = la.listen_id"
            " JOIN artists a ON a.artist_norm = la.artist_norm"
            " WHERE l.item_kind = 'track'"
            " GROUP BY la.artist_norm"
            " HAVING first >= ?"
            " ORDER BY first DESC LIMIT ?",
            [start or 0, LIST_LIMIT],
        ).fetchall()

        together = conn.execute(
            "SELECT a.artist_name AS left_name, b.artist_name AS right_name,"
            " COUNT(DISTINCT la.id) AS score"
            " FROM listen_artists a"
            " JOIN listens la ON la.id = a.listen_id"
            " JOIN listens lb ON lb.context_uri = la.context_uri"
            "   AND lb.context_uri <> '' AND lb.id <> la.id"
            " JOIN listen_artists b ON b.listen_id = lb.id"
            "   AND b.artist_norm > a.artist_norm"
            " WHERE la.item_kind = 'track' AND lb.item_kind = 'track'"
            + (f" AND la.started_epoch >= {int(start)}" if start is not None else "")
            + (f" AND la.started_epoch < {int(end)}" if end is not None else "")
            + " GROUP BY a.artist_norm, b.artist_norm"
            + " ORDER BY score DESC LIMIT ?",
            [TOGETHER_LIMIT],
        ).fetchall()

    def rows(items, reason=None):
        result = []
        for row in items:
            item = {
                "name": row["title"],
                "artists": _text_list(row["artists"]),
                "plays": int(row["plays"]),
                "ms": int(row["ms"]),
                "last_played": stats._iso_local(row["last"]),
            }
            if reason:
                item["reason"] = reason(row)
            result.append(item)
        return result

    return {
        "period": period,
        "rediscover": rows(
            rediscover,
            lambda row: f"Sin sonar desde {stats._iso_local(row['last'])[:10]}",
        ),
        "rediscover_window_days": rediscover_days,
        "deep_cuts": [
            {
                "name": row["title"],
                "artists": _text_list(row["artists"]),
                "first_played": stats._iso_local(row["first"]),
                "last_played": stats._iso_local(row["last"]),
                "reason": "Solo la has escuchado una vez",
            }
            for row in deep_cuts
        ],
        "new_artists": [
            {
                "name": row["name"],
                "plays": int(row["plays"]),
                "first_played": stats._iso_local(row["first"]),
                "reason": f"Primera escucha el {stats._iso_local(row['first'])[:10]}",
            }
            for row in new_artists
        ],
        "together": [
            {
                "left": row["left_name"],
                "right": row["right_name"],
                "score": int(row["score"]),
                "reason": f"Coinciden en {int(row['score'])} pistas",
            }
            for row in together
        ],
    }


def _text_list(raw: Any) -> list[str]:
    try:
        value = json.loads(raw or "[]")
    except ValueError:
        return []
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]

