import json
import tempfile
import unittest
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from unittest import mock

import recap
import stats


def utc_z(local_naive: datetime) -> str:
    """Turn a naive local datetime into the UTC 'Z' form used by Spotatui."""
    return local_naive.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record(
    start_local: datetime,
    title: str,
    artist: str,
    *,
    listened_ms: int = 180_000,
    duration_ms: int = 200_000,
    album: str = "",
    kind: str = "track",
) -> dict:
    slug = title.lower().replace(" ", "-")
    return {
        "started_at": utc_z(start_local),
        "ended_at": utc_z(start_local + timedelta(milliseconds=duration_ms)),
        "listened_ms": listened_ms,
        "duration_ms": duration_ms,
        "qualified": True,
        "title": title,
        "artists": [artist],
        "album": album,
        "item_kind": kind,
        "item_id": slug,
        "item_uri": f"spotify:{kind}:{slug}",
        "context_uri": "spotify:playlist:test",
        "source": "native_context",
    }


class RecapTests(unittest.TestCase):
    """Synthetic history:

    * 2024-11-27: one track by "Antiguo Artista".
    * 2025-11-27: the same "Viejo Tema" played twice by "Viejo Artista".
    * 2026-03-15: 93 bulk plays at 21:00 by "Alpha".
    * 2026-11-21 … 2026-11-27: a clean 7-day streak plus two extra listens.
    """

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

        self.db = self.root / "cache" / "stats.sqlite"
        patcher = mock.patch.object(stats, "db_path", return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.history = self.root / "listens.jsonl"
        self.now = datetime.combine(date(2026, 11, 27), time(18, 0))

        records = [
            record(
                datetime(2024, 11, 27, 12, 0),
                "Antiguo",
                "Antiguo Artista",
                album="Viejo Álbum",
            ),
            record(
                datetime(2025, 11, 27, 15, 0),
                "Viejo Tema",
                "Viejo Artista",
                album="Álbum Viejo",
            ),
            record(
                datetime(2025, 11, 27, 15, 5),
                "Viejo Tema",
                "Viejo Artista",
                album="Álbum Viejo",
            ),
        ]
        for index in range(1, 94):
            records.append(
                record(
                    datetime(2026, 3, 15, 21, 0),
                    f"Bulk {index:02d}",
                    "Alpha",
                    listened_ms=200_000,
                )
            )

        november = [
            (date(2026, 11, 21), "Uno", "Alpha", "Album A"),
            (date(2026, 11, 22), "Dos", "Alpha", "Album A"),
            (date(2026, 11, 23), "Tres", "Alpha", "Album A"),
            (date(2026, 11, 24), "Cuatro", "Beta", "Album B"),
            (date(2026, 11, 25), "Cinco", "Beta", "Album B"),
            (date(2026, 11, 26), "Seis", "Gamma", "Album C"),
            (date(2026, 11, 27), "Siete", "Gamma", "Album C"),
        ]
        for day, title, artist, album in november:
            records.append(
                record(datetime.combine(day, time(10, 0)), title, artist, album=album)
            )

        records.append(
            record(
                datetime(2026, 11, 27, 11, 0),
                "Viejo Tema",
                "Viejo Artista",
                album="Álbum Viejo",
            )
        )
        records.append(
            record(
                datetime(2026, 11, 27, 12, 0),
                "Nuevo Hoy",
                "Artista Fresco",
                album="Album Fresco",
            )
        )

        self.history.write_text(
            "\n".join(json.dumps(item, ensure_ascii=False) for item in records) + "\n",
            encoding="utf-8",
        )
        recap.invalidate()

    def test_year_totals_and_highlights(self):
        payload = recap.build("year", path=self.history, now=self.now)

        self.assertEqual(payload["period"], "year")
        self.assertTrue(payload["generated_at"].startswith("2026-11-27T18:00:00"))
        self.assertEqual(payload["total_plays"], 102)
        self.assertEqual(payload["total_ms"], 20_220_000)
        self.assertEqual(payload["unique_tracks"], 102)
        self.assertEqual(payload["unique_artists"], 5)
        self.assertEqual(payload["unique_albums"], 5)

        self.assertEqual(len(payload["top_tracks"]), 10)
        self.assertEqual(payload["top_artists"][0]["name"], "Alpha")

        self.assertEqual(payload["busiest_day"], {"date": "2026-03-15", "plays": 93})
        self.assertEqual(payload["busiest_hour"], {"hour": 21, "plays": 93})
        self.assertEqual(payload["busiest_month"], {"month": "2026-03", "plays": 93})

        self.assertEqual(
            payload["longest_streak"],
            {"days": 7, "start": "2026-11-21", "end": "2026-11-27"},
        )
        self.assertEqual(payload["current_streak"], 7)
        self.assertEqual(payload["skip_rate"], 0.0)
        self.assertTrue(payload["first_play"].startswith("2026-03-15T21:00:00"))
        self.assertTrue(payload["last_play"].startswith("2026-11-27T12:00:00"))

    def test_new_artists_excludes_artists_first_heard_before_the_period(self):
        payload = recap.build("year", path=self.history, now=self.now)

        # Alpha, Beta, Gamma and Artista Fresco are new in 2026; Viejo Artista
        # was first heard in 2025 even though they play again in 2026.
        self.assertEqual(payload["new_artists"], 4)
        self.assertEqual(payload["unique_artists"], 5)

    def test_on_this_day_uses_previous_years_and_dedupes_tracks(self):
        payload = recap.build("year", path=self.history, now=self.now)

        self.assertEqual(
            payload["on_this_day"],
            [
                {"year": 2025, "tracks": ["Viejo Tema"]},
                {"year": 2024, "tracks": ["Antiguo"]},
            ],
        )

    def test_short_periods_and_all_history(self):
        week = recap.build("7d", path=self.history, now=self.now)
        self.assertEqual(week["total_plays"], 9)
        self.assertEqual(week["busiest_day"], {"date": "2026-11-27", "plays": 3})
        self.assertEqual(week["busiest_hour"], {"hour": 10, "plays": 7})
        self.assertEqual(week["new_artists"], 3)  # Beta, Gamma, Artista Fresco
        self.assertEqual(week["longest_streak"]["days"], 7)

        everything = recap.build("all", path=self.history, now=self.now)
        self.assertEqual(everything["total_plays"], 105)
        self.assertEqual(everything["total_ms"], 20_760_000)
        self.assertEqual(everything["new_artists"], 6)

    def test_achievements_use_real_history_thresholds(self):
        items = recap.achievements(path=self.history, now=self.now)
        ids = [item["id"] for item in items]

        self.assertEqual(
            ids, ["first_listen", "plays_100", "new_artist_today", "streak_7"]
        )
        by_id = {item["id"]: item for item in items}
        self.assertEqual(by_id["first_listen"]["unlocked_at"], "2024-11-27")
        self.assertEqual(by_id["plays_100"]["unlocked_at"], "2026-11-24")
        self.assertEqual(by_id["streak_7"]["unlocked_at"], "2026-11-27")
        self.assertEqual(by_id["new_artist_today"]["unlocked_at"], "2026-11-27")
        self.assertNotIn("plays_1000", by_id)
        self.assertNotIn("artists_10", by_id)

        unlocked = [item["unlocked_at"] for item in items]
        self.assertEqual(unlocked, sorted(unlocked))
        self.assertEqual(len(set(ids)), len(ids))
        for item in items:
            self.assertEqual(
                set(item), {"id", "title", "description", "unlocked_at"}
            )

    def test_empty_history_returns_a_zeroed_payload(self):
        payload = recap.build(
            "year", path=self.root / "absent.jsonl", now=self.now
        )
        self.assertEqual(payload["period"], "year")
        self.assertEqual(payload["total_plays"], 0)
        self.assertEqual(payload["total_ms"], 0)
        self.assertEqual(payload["unique_tracks"], 0)
        self.assertEqual(payload["unique_artists"], 0)
        self.assertEqual(payload["unique_albums"], 0)
        self.assertEqual(payload["top_tracks"], [])
        self.assertEqual(payload["top_artists"], [])
        self.assertEqual(payload["top_albums"], [])
        self.assertIsNone(payload["busiest_day"])
        self.assertIsNone(payload["busiest_hour"])
        self.assertIsNone(payload["busiest_month"])
        self.assertEqual(
            payload["longest_streak"], {"days": 0, "start": None, "end": None}
        )
        self.assertEqual(payload["current_streak"], 0)
        self.assertEqual(payload["skip_rate"], 0.0)
        self.assertIsNone(payload["first_play"])
        self.assertIsNone(payload["last_play"])
        self.assertEqual(payload["new_artists"], 0)
        self.assertEqual(payload["on_this_day"], [])

        self.assertEqual(
            recap.achievements(path=self.root / "absent.jsonl", now=self.now), []
        )

    def test_new_rows_are_visible_without_a_manual_invalidate(self):
        before = recap.build("year", path=self.history, now=self.now)
        self.assertEqual(before["total_plays"], 102)

        extra = record(
            datetime(2026, 11, 27, 13, 0), "Tarde", "Artista Tarde", album=""
        )
        with self.history.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(extra, ensure_ascii=False) + "\n")

        after = recap.build("year", path=self.history, now=self.now)
        self.assertEqual(after["total_plays"], 103)

        recap.invalidate()
        self.assertEqual(
            recap.build("year", path=self.history, now=self.now)["total_plays"], 103
        )

    def test_rejects_unknown_period(self):
        with self.assertRaises(ValueError):
            recap.build("90d", path=self.history, now=self.now)


if __name__ == "__main__":
    unittest.main()
