"""Build an interactive map of the local listening history.

The graph is deliberately derived from data we already have: the SQLite index
of Spotatui listens and the insights computed from it. No Spotify session, API
key or library crawl is involved.

Node kinds: ``artist``, ``album``, ``track`` and ``context`` (playlist/album
context). Edges are facts already in the index: an artist performs a track or
album, a context contains an artist, two artists often appear together, and a
track belongs to an album when the album is in the top set.
"""

from __future__ import annotations

from typing import Any

import insights
import stats

MAX_ARTISTS = 14
MAX_ALBUMS = 10
MAX_TRACKS = 14
MAX_CONTEXTS = 8
MAX_EDGES = 240


def _artist_id(name: str) -> str:
    return "artist:" + stats.normalize_artist(name)


def _album_id(artist: str, album: str) -> str:
    return "album:" + stats.normalize_artist(artist) + "|" + stats.normalize_artist(album)


def _track_id(title: str, artists: list[str]) -> str:
    return (
        "track:"
        + stats.normalize_artist(title)
        + "|"
        + "|".join(sorted(stats.normalize_artist(item) for item in artists))
    )


def _context_id(uri: str) -> str:
    return "context:" + uri


def _top_tracks(period: str, now: Any = None) -> list[dict[str, Any]]:
    now_local = stats._local_now(now)
    start, end, _, _ = stats._period_bounds(period, now_local)
    where, params = stats._filters(
        start, end, ("item_kind = 'track'", "title_norm <> ''")
    )
    with stats._connect() as conn:
        rows = conn.execute(
            "SELECT title, artists, album, album_norm,"
            " COUNT(*) AS plays, COALESCE(SUM(listened_ms), 0) AS ms"
            " FROM listens" + where
            + " GROUP BY title_norm, artists_norm"
            + " ORDER BY ms DESC, plays DESC, title COLLATE NOCASE ASC LIMIT ?",
            [*params, MAX_TRACKS],
        ).fetchall()
    return [
        {
            "title": row["title"],
            "artists": insights._text_list(row["artists"]),
            "album": row["album"] or "",
            "plays": int(row["plays"]),
            "ms": int(row["ms"]),
        }
        for row in rows
    ]


def _top_albums(period: str, now: Any = None) -> list[dict[str, Any]]:
    now_local = stats._local_now(now)
    start, end, _, _ = stats._period_bounds(period, now_local)
    where, params = stats._filters(
        start, end, ("item_kind = 'track'", "album_norm <> ''")
    )
    with stats._connect() as conn:
        rows = conn.execute(
            "SELECT album, artists, COUNT(*) AS plays,"
            " COALESCE(SUM(listened_ms), 0) AS ms"
            " FROM listens" + where
            + " GROUP BY album_norm"
            + " ORDER BY ms DESC, plays DESC, album COLLATE NOCASE ASC LIMIT ?",
            [*params, MAX_ALBUMS],
        ).fetchall()
    return [
        {
            "name": row["album"],
            "artists": insights._text_list(row["artists"]),
            "plays": int(row["plays"]),
            "ms": int(row["ms"]),
        }
        for row in rows
    ]


def _context_artists(contexts: list[dict[str, Any]], artist_ids: set[str]) -> list[dict[str, Any]]:
    uris = [context["uri"] for context in contexts if context.get("uri")]
    if not uris:
        return []
    placeholders = ",".join("?" for _ in uris)
    with stats._connect() as conn:
        rows = conn.execute(
            "SELECT l.context_uri AS context_uri, la.artist_norm AS artist_norm,"
            " COUNT(*) AS plays"
            " FROM listens l"
            " JOIN listen_artists la ON la.listen_id = l.id"
            " WHERE l.item_kind = 'track' AND l.context_uri IN ("
            + placeholders
            + ")"
            + " GROUP BY l.context_uri, la.artist_norm"
            + " ORDER BY plays DESC LIMIT 80",
            uris,
        ).fetchall()
    return [
        {
            "context": row["context_uri"],
            "artist": row["artist_norm"],
            "plays": int(row["plays"]),
        }
        for row in rows
        if "artist:" + row["artist_norm"] in artist_ids
    ]


def build(
    period: str = "30d",
    now: Any = None,
    names: dict[str, str] | None = None,
    images: dict[str, str] | None = None,
) -> dict[str, Any]:
    overview = insights.overview(period, now=now, names=names, images=images)
    recommendations = insights.recommendations(period, now=now)
    albums = _top_albums(period, now)
    tracks = _top_tracks(period, now)

    nodes: list[dict[str, Any]] = []
    ids: set[str] = set()
    artist_ids: set[str] = set()

    for artist in overview.get("artists", [])[:MAX_ARTISTS]:
        name = str(artist.get("name") or "").strip()
        if not name:
            continue
        node_id = _artist_id(name)
        if node_id in ids:
            continue
        ids.add(node_id)
        artist_ids.add(node_id)
        nodes.append(
            {
                "id": node_id,
                "type": "artist",
                "label": name,
                "plays": int(artist.get("plays") or 0),
                "ms": int(artist.get("ms") or 0),
                "image_url": "",
            }
        )

    for album in albums[:MAX_ALBUMS]:
        name = str(album.get("name") or "").strip()
        artists = album.get("artists") or []
        artist = str(artists[0] if artists else "")
        if not name:
            continue
        node_id = _album_id(artist, name)
        if node_id in ids:
            continue
        ids.add(node_id)
        nodes.append(
            {
                "id": node_id,
                "type": "album",
                "label": name,
                "artists": artists,
                "plays": int(album.get("plays") or 0),
                "ms": int(album.get("ms") or 0),
                "image_url": "",
            }
        )

    for track in tracks:
        name = str(track.get("title") or "").strip()
        artists = track.get("artists") or []
        if not name:
            continue
        node_id = _track_id(name, artists)
        if node_id in ids:
            continue
        ids.add(node_id)
        nodes.append(
            {
                "id": node_id,
                "type": "track",
                "label": name,
                "artists": artists,
                "album": track.get("album") or "",
                "plays": int(track.get("plays") or 0),
                "ms": int(track.get("ms") or 0),
                "image_url": "",
            }
        )

    contexts = []
    for context in overview.get("contexts", [])[:MAX_CONTEXTS]:
        uri = str(context.get("uri") or "")
        if not uri:
            continue
        node_id = _context_id(uri)
        if node_id in ids:
            continue
        ids.add(node_id)
        item = {
            "id": node_id,
            "type": "context",
            "label": str(context.get("label") or uri),
            "plays": int(context.get("plays") or 0),
            "ms": int(context.get("ms") or 0),
            "uri": uri,
            "image_url": str(context.get("image_url") or ""),
        }
        nodes.append(item)
        contexts.append(item)

    edges: list[dict[str, Any]] = []
    edge_keys: set[tuple[str, str, str]] = set()

    def add_edge(
        source: str, target: str, kind: str, weight: int = 1
    ) -> None:
        if source == target or source not in ids or target not in ids:
            return
        key = (source, target, kind)
        if key in edge_keys:
            return
        edge_keys.add(key)
        edges.append(
            {"source": source, "target": target, "kind": kind, "weight": max(1, weight)}
        )

    for node in nodes:
        if node["type"] == "album":
            artist = (node.get("artists") or [""])[0]
            add_edge(_artist_id(artist), node["id"], "album", node["plays"])
        elif node["type"] == "track":
            for artist in node.get("artists") or []:
                add_edge(_artist_id(artist), node["id"], "track", node["plays"])
            album = node.get("album") or ""
            if album:
                for artist in node.get("artists") or [""]:
                    add_edge(_album_id(artist, album), node["id"], "track", node["plays"])

    for pair in recommendations.get("together", []):
        left = _artist_id(str(pair.get("left") or ""))
        right = _artist_id(str(pair.get("right") or ""))
        if left in artist_ids and right in artist_ids:
            add_edge(left, right, "together", int(pair.get("score") or 1))

    for link in _context_artists(contexts, artist_ids):
        add_edge(
            _context_id(link["context"]),
            "artist:" + link["artist"],
            "context",
            link["plays"],
        )

    edges = edges[:MAX_EDGES]
    return {
        "period": period,
        "nodes": nodes,
        "edges": edges,
    }
