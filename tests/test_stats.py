import json
import os
import tempfile
import unittest
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from unittest import mock

import stats


def utc_z(local_naive: datetime) -> str:
    """Turn a naive local datetime into the UTC 'Z' form used by Spotatui."""
    return (
        local_naive.astimezone(timezone.utc)
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )


class StatsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

        self.old_cache = os.environ.get("XDG_CACHE_HOME")
        os.environ["XDG_CACHE_HOME"] = str(self.root / "cache")
        self.old_state = os.environ.get("XDG_STATE_HOME")
        os.environ["XDG_STATE_HOME"] = str(self.root / "state")

        self.history = stats.history_path()
        self.history.parent.mkdir(parents=True)

        self.days = (date(2026, 11, 24), date(2026, 11, 25), date(2026, 11, 26))
        self.now = datetime.combine(self.days[2], time(18, 0))

        self.first = self.make(
            self.at(0, 20, 0), "Malamente", "Rosalía",
            180_000, 200_000, album="El Mal Querer",
        )
        self.second = self.make(
            self.at(0, 20, 5), "One More Time", "Daft Punk",
            200_000, 320_000, album="Discovery",
        )
        self.crossing = self.make(
            self.at(1, 23, 58), "Bagdad", "Rosalía",
            240_000, 240_000, album="El Mal Querer",
            ended_local=self.at(2, 0, 2),
        )
        self.episode = self.make(
            self.at(2, 10, 0), "Morning Radio", "Radio Host",
            600_000, 3_600_000, kind="episode",
        )
        self.skip = self.make(
            self.at(2, 11, 0), "Around the World", "Daft Punk",
            20_000, 300_000, album="Homework", qualified=False,
        )
        self.last = self.make(
            self.at(2, 12, 0), "Di Mi Nombre", "Rosalía",
            210_000, 210_000, album="El Mal Querer",
        )

        lines = [
            json.dumps(self.first, ensure_ascii=False),
            json.dumps(self.second, ensure_ascii=False),
            json.dumps(self.crossing, ensure_ascii=False),
            '{"started_at": "2026-11-26T09:00:00Z", "title": "broken',
            json.dumps(self.episode, ensure_ascii=False),
            json.dumps(self.skip, ensure_ascii=False),
            json.dumps(self.first, ensure_ascii=False),  # duplicate via item_uri
            json.dumps(self.last, ensure_ascii=False),  # no trailing newline
        ]
        self.history.write_text("\n".join(lines), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()
        for name, value in (
            ("XDG_CACHE_HOME", self.old_cache),
            ("XDG_STATE_HOME", self.old_state),
        ):
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    def at(self, day: int, hour: int, minute: int) -> datetime:
        return datetime.combine(self.days[day], time(hour, minute))

    def make(
        self,
        start_local,
        title,
        artist,
        listened_ms,
        duration_ms,
        *,
        kind="track",
        album="",
        qualified=True,
        uri=None,
        ended_local=None,
    ):
        if ended_local is None:
            ended_local = start_local + timedelta(milliseconds=duration_ms)
        return {
            "started_at": utc_z(start_local),
            "ended_at": utc_z(ended_local),
            "listened_ms": listened_ms,
            "duration_ms": duration_ms,
            "qualified": qualified,
            "title": title,
            "artists": [artist],
            "album": album,
            "item_kind": kind,
            "item_id": title.lower().replace(" ", "-"),
            "item_uri": (
                uri if uri is not None else f"spotify:{kind}:{title.lower()}"
            ),
            "context_uri": "spotify:playlist:test",
            "source": "native_context",
        }

    def test_refresh_is_incremental_and_handles_tails(self):
        self.assertEqual(stats.refresh(self.history), 6)
        self.assertEqual(stats.refresh(self.history), 0)

        extra = self.make(
            self.at(2, 13, 0), "Get Lucky", "Daft Punk",
            150_000, 200_000, album="Random Access Memories",
        )
        blob = json.dumps(extra).encode()  # ASCII, safe to split anywhere

        # A trailing, still incomplete JSON object must not be ingested.
        with self.history.open("ab") as handle:
            handle.write(b"\n" + blob[:40])
        self.assertEqual(stats.refresh(self.history), 0)
        self.assertEqual(sum(stats.summary("7d", self.history, now=self.now)["hours"]), 6)

        # Completing the line lets the next refresh pick it up exactly once.
        with self.history.open("ab") as handle:
            handle.write(blob[40:] + b"\n")
        self.assertEqual(stats.refresh(self.history), 1)
        self.assertEqual(sum(stats.summary("7d", self.history, now=self.now)["hours"]), 7)
        self.assertEqual(stats.refresh(self.history), 0)

    def test_summary_totals_charts_streaks_and_skip_rate(self):
        result = stats.summary("7d", self.history, now=self.now)

        self.assertEqual(result["total_ms"], 1_450_000)
        self.assertEqual(result["qualified_count"], 5)
        self.assertEqual(result["unique_tracks"], 5)
        self.assertEqual(result["unique_artists"], 2)

        artists = result["top_artists"]
        self.assertEqual([artist["name"] for artist in artists], ["Rosalía", "Daft Punk"])
        self.assertEqual(artists[0]["plays"], 3)
        self.assertEqual(artists[0]["ms"], 630_000)
        self.assertEqual(artists[1]["plays"], 2)
        self.assertEqual(artists[1]["ms"], 220_000)

        albums = result["top_albums"]
        self.assertEqual(albums[0]["name"], "El Mal Querer")
        self.assertEqual(albums[0]["ms"], 630_000)
        self.assertEqual(albums[0]["plays"], 3)
        self.assertEqual(albums[0]["artists"], ["Rosalía"])

        titles = [track["name"] for track in result["top_tracks"]]
        self.assertEqual(len(titles), 5)
        self.assertEqual(titles[0], "Bagdad")
        self.assertNotIn("Morning Radio", titles)  # episodes are not music
        self.assertIn("Around the World", titles)

        self.assertEqual(sum(result["hours"]), 6)
        self.assertEqual(result["hours"][20], 2)
        self.assertEqual(result["hours"][23], 1)
        self.assertEqual(result["hours"][10], 1)  # the episode counts here
        self.assertEqual(sum(result["weekdays"]), 6)
        self.assertEqual(result["weekdays"][self.days[0].weekday()], 2)

        self.assertEqual(result["day_streak"], 3)
        self.assertEqual(result["max_streak"], 3)
        self.assertAlmostEqual(result["skip_rate"], 0.2)  # 1 of 5 tracks
        self.assertEqual(datetime.fromisoformat(result["first_play"]).hour, 20)
        self.assertEqual(datetime.fromisoformat(result["last_play"]).hour, 12)

    def test_periods_limit_totals_but_streaks_are_all_time(self):
        result = stats.summary(
            "7d", self.history, now=datetime.combine(self.days[0], time(18, 0))
        )
        self.assertEqual(result["total_ms"], 380_000)
        self.assertEqual(result["unique_tracks"], 2)
        self.assertEqual(result["unique_artists"], 2)
        self.assertEqual(result["day_streak"], 1)
        self.assertEqual(result["max_streak"], 3)

        month = stats.summary("month", self.history, now=self.now)
        self.assertEqual(month["total_ms"], 1_450_000)
        everything = stats.summary("all", self.history, now=self.now)
        self.assertEqual(everything["total_ms"], 1_450_000)

    def test_daily_series_uses_local_days_and_fills_gaps(self):
        series = stats.daily("7d", self.history, now=self.now)
        self.assertEqual(len(series), 7)
        self.assertEqual(series[-1]["date"], self.days[2].isoformat())
        by_date = {entry["date"]: entry for entry in series}

        first_day = by_date[self.days[0].isoformat()]
        self.assertEqual((first_day["plays"], first_day["ms"]), (2, 380_000))

        # The 23:58 listen belongs to the day it started, not the next one.
        second_day = by_date[self.days[1].isoformat()]
        self.assertEqual((second_day["plays"], second_day["ms"]), (1, 240_000))

        third_day = by_date[self.days[2].isoformat()]
        self.assertEqual((third_day["plays"], third_day["ms"]), (3, 830_000))
        self.assertEqual(
            series[0]["date"], (self.days[2] - timedelta(days=6)).isoformat()
        )

    def test_dedup_without_item_uri(self):
        record = self.make(
            self.at(0, 9, 0), "No URI Song", "Test Artist", 120_000, 200_000, uri=""
        )
        other_file = self.root / "nouri.jsonl"
        other_file.write_text(
            json.dumps(record, ensure_ascii=False)
            + "\n"
            + json.dumps(record, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )
        self.assertEqual(stats.refresh(other_file), 1)
        self.assertEqual(stats.refresh(other_file), 0)

    def test_heatmap_ends_today_and_fills_gaps(self):
        data = stats.heatmap(30, now=self.now)
        self.assertEqual(len(data["days"]), 30)
        self.assertEqual(data["end"], self.days[2].isoformat())
        self.assertEqual(data["start"], (self.days[2] - timedelta(days=29)).isoformat())
        by_day = {item["date"]: item for item in data["days"]}
        self.assertGreater(by_day[self.days[0].isoformat()]["ms"], 0)
        self.assertGreater(data["total_ms"], 0)
        self.assertGreater(data["max_ms"], 0)

    def test_missing_history_returns_zero(self):
        self.assertEqual(stats.refresh(self.root / "absent.jsonl"), 0)

    def test_rejects_unknown_period(self):
        with self.assertRaises(ValueError):
            stats.summary("90d", self.history, now=self.now)
        with self.assertRaises(ValueError):
            stats.daily("90d", self.history, now=self.now)

    def test_artist_normalization(self):
        self.assertEqual(stats.normalize_artist("  Beyoncé   Knowles "), "beyonce knowles")
        self.assertEqual(stats.normalize_artist("ROSALÍA"), "rosalia")
        self.assertEqual(stats.normalize_artist(""), "")

    def test_paths_follow_xdg_environment(self):
        self.assertEqual(self.history, self.root / "state" / "spotatui" / "history" / "listens.jsonl")
        self.assertEqual(
            stats.db_path(), self.root / "cache" / "spotatui-visualizer" / "stats.sqlite"
        )
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "relative/path"}):
            self.assertTrue(
                str(stats.history_path()).endswith(
                    "/.local/state/spotatui/history/listens.jsonl"
                )
            )


if __name__ == "__main__":
    unittest.main()
