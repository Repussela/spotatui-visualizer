"""Standalone HTML export for the listening recap.

Everything is inlined (no scripts, no external assets) and every user-provided
string is escaped, because track and artist names come from the listening
history.
"""

from __future__ import annotations

import html
from typing import Any

STYLES = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body {
  margin: 0; padding: 40px 24px; background: #080b0e; color: #f5f7f8;
  font-family: Inter, "Hanken Grotesk", system-ui, sans-serif;
}
.wrap { max-width: 860px; margin: 0 auto; }
.kicker { color: #56e39a; font-size: 12px; font-weight: 800; letter-spacing: .16em; text-transform: uppercase; }
h1 { margin: 6px 0 4px; font-size: 48px; letter-spacing: -.04em; }
.total { margin: 18px 0 6px; font-size: 64px; font-weight: 900; letter-spacing: -.05em; }
.sub { color: #a2abb4; font-size: 14px; }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 24px; }
.card { padding: 14px 16px; border: 1px solid #ffffff14; border-radius: 14px; background: #12171b; }
.label { color: #a2abb4; font-size: 11px; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; }
.value { margin-top: 6px; font-size: 22px; font-weight: 800; }
ol { margin: 8px 0 0; padding: 0; list-style: none; }
li { display: flex; justify-content: space-between; gap: 12px; padding: 3px 0; font-size: 14px; }
li span:first-child { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.badge { display: inline-block; margin: 4px 4px 0 0; padding: 5px 10px; border: 1px solid #56e39a73; border-radius: 999px; font-size: 12px; }
footer { margin-top: 28px; color: #a2abb4; font-size: 12px; }
@media (max-width: 640px) { .grid { grid-template-columns: minmax(0, 1fr); } h1 { font-size: 34px; } .total { font-size: 44px; } }
"""


def _e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _duration(ms: Any) -> str:
    minutes = round((int(ms) if str(ms).lstrip("-").isdigit() else 0) / 60000)
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60} min"


def _list(title: str, items: Any) -> str:
    rows = []
    for index, item in enumerate((items or [])[:10], start=1):
        if not isinstance(item, dict):
            continue
        rows.append(
            f"<li><span>{index}. {_e(item.get('name'))}</span>"
            f"<span>{_e(item.get('plays'))}</span></li>"
        )
    body = "".join(rows) or "<li><span>Sin datos</span><span></span></li>"
    return f'<div class="card"><div class="label">{_e(title)}</div><ol>{body}</ol></div>'


def render_html(payload: dict[str, Any], achievements: list[dict[str, Any]] | None = None) -> str:
    period = payload.get("period", "year")
    generated = payload.get("generated_at")
    year = ""
    if isinstance(generated, str) and len(generated) >= 4:
        year = generated[:4]
    title = f"Tu {year} en Spotatui" if period == "year" and year else "Tu recap de Spotatui"

    stats = [
        ("Artistas nuevos", payload.get("new_artists", 0)),
        ("Álbumes", payload.get("unique_albums", 0)),
        ("Racha más larga", f"{((payload.get('longest_streak') or {}).get('days') or 0)} días"),
        ("Tasa de salto", f"{round((float(payload.get('skip_rate') or 0)) * 100)}%"),
    ]
    if payload.get("busiest_day"):
        day = payload["busiest_day"]
        stats.append(("Día más activo", f"{day.get('date')} · {day.get('plays')} escuchas"))
    if payload.get("busiest_hour"):
        hour = payload["busiest_hour"]
        stats.append(("Hora favorita", f"{hour.get('hour')}:00 · {hour.get('plays')} escuchas"))

    cards = "".join(
        f'<div class="card"><div class="label">{_e(label)}</div>'
        f'<div class="value">{_e(value)}</div></div>'
        for label, value in stats
    )
    lists = _list("Top artistas", payload.get("top_artists")) + _list(
        "Top pistas", payload.get("top_tracks")
    )

    on_this_day = ""
    entries = payload.get("on_this_day") or []
    if isinstance(entries, list) and entries:
        rows = "".join(
            f"<li><span>{_e(entry.get('year'))}</span>"
            f"<span>{_e(' · '.join((entry.get('tracks') or [])[:3]))}</span></li>"
            for entry in entries
            if isinstance(entry, dict)
        )
        on_this_day = (
            f'<div class="card"><div class="label">En este día</div><ol>{rows}</ol></div>'
        )

    badges = ""
    if achievements:
        items = "".join(
            f'<span class="badge">{_e(entry.get("title"))}</span>'
            for entry in achievements
            if isinstance(entry, dict)
        )
        badges = (
            '<div class="card"><div class="label">Logros</div>'
            f'<div>{items}</div></div>'
        )

    sub = (
        f"{_e(payload.get('total_plays', 0))} escuchas · "
        f"{_e(payload.get('unique_artists', 0))} artistas · "
        f"{_e(payload.get('unique_albums', 0))} álbumes"
    )

    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{_e(title)}</title>
<style>{STYLES}</style>
</head>
<body>
<div class="wrap">
  <div class="kicker">Spotatui Visualizer</div>
  <h1>{_e(title)}</h1>
  <div class="total">{_e(_duration(payload.get("total_ms", 0)))}</div>
  <div class="sub">{sub}</div>
  <div class="grid">{cards}{lists}{on_this_day}{badges}</div>
  <footer>Generado localmente desde tu historial de Spotatui. No se ha subido nada a internet.</footer>
</div>
</body>
</html>
"""


def _chip_row(items: Any, label: str) -> str:
    chips = "".join(
        f'<span class="badge">{_e(label.format(**item))}</span>'
        for item in (items or [])[:10]
        if isinstance(item, dict)
    )
    return chips or '<span class="sub">Sin datos</span>'


def render_recommendations_html(data: dict[str, Any]) -> str:
    """Standalone page with the Discover sections (local data only)."""
    overview = data.get("overview") or {}
    recs = data.get("recommendations") or {}
    completion = overview.get("completion") or {}
    period = data.get("period", "30d")

    cards = "".join(
        [
            f'<div class="card"><div class="label">Artistas nuevos</div><div class="value">{len(recs.get("new_artists") or [])}</div></div>',
            f'<div class="card"><div class="label">Contextos</div><div class="value">{_e(overview.get("context_total", 0))}</div></div>',
            f'<div class="card"><div class="label">Escucha completa</div><div class="value">{round((completion.get("average") or 0) * 100)}%</div></div>',
            f'<div class="card"><div class="label">Fuentes</div><div class="value">{len(overview.get("sources") or [])}</div></div>',
        ]
    )

    def list_card(title: str, items: Any, with_artists: bool = True) -> str:
        rows = []
        for index, item in enumerate((items or [])[:10], start=1):
            if not isinstance(item, dict):
                continue
            artists = " · ".join(item.get("artists") or []) if with_artists else ""
            text = item.get("name") or item.get("label") or ""
            if artists:
                text = f"{text} · {artists}"
            rows.append(
                f"<li><span>{index}. {_e(text)}</span>"
                f"<span>{_e(item.get('plays', ''))}</span></li>"
            )
        if not rows:
            rows.append('<li><span>Sin datos</span><span></span></li>')
        return f'<div class="card"><div class="label">{_e(title)}</div><ol>{"".join(rows)}</ol></div>'

    pairs = '<div class="card"><div class="label">Suelen sonar juntos</div><div>'
    pairs += _chip_row(recs.get("together"), "{left} + {right}")
    pairs += "</div></div>"

    sources = '<div class="card"><div class="label">Fuentes</div><div>'
    sources += _chip_row(overview.get("sources"), "{label} · {plays}")
    sources += "</div></div>"

    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Descubrir en Spotatui</title>
<style>{STYLES}</style>
</head>
<body>
<div class="wrap">
  <div class="kicker">Spotatui Visualizer · {_e(period)}</div>
  <h1>Descubrir</h1>
  <div class="sub">Recomendaciones y afinidades calculadas en local desde tu historial.</div>
  <div class="grid">{cards}</div>
  <div class="grid">
    {list_card("Redescubre", recs.get("rediscover"))}
    {list_card("Joyas ocultas", recs.get("deep_cuts"))}
    {list_card("Artistas nuevos", recs.get("new_artists"), with_artists=False)}
    <div class="card"><div class="label">Artistas parecidos</div><div>{_chip_row(recs.get("related"), "{name} · {seed}")}</div></div>
    {list_card("Listas y álbumes", overview.get("contexts"), with_artists=False)}
    {pairs}
    {sources}
  </div>
  <footer>Generado localmente. No se ha subido nada a internet.</footer>
</div>
</body>
</html>
"""
