import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import insights
import stats

NOW = datetime(2026, 12, 1, 12, 0, 0)


def listen(title, artists, album, context, source, start, listened=200000, duration=220000, kind="track"):
    return {
        "started_at": start,
        "ended_at": start,
        "listened_ms": listened,
        "duration_ms": duration,
        "qualified": listened >= duration * 0.5,
        "title": title,
        "artists": artists,
        "album": album,
        "item_kind": kind,
        "item_id": None,
        "item_uri": f"spotify:track:{title.lower().replace(' ', '-')}",
        "context_uri": context,
        "source": source,
    }


class InsightsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.history = self.root / "listens.jsonl"
        rows = [
            listen("Song A", ["Artist One"], "Album X", "spotify:album:album-x", "native_context", "2026-11-01T20:00:00Z"),
            listen("Song B", ["Artist Two"], "Album X", "spotify:album:album-x", "native_context", "2026-11-01T20:05:00Z"),
            listen("Song A", ["Artist One"], "Album X", "spotify:album:album-x", "native_context", "2026-11-02T20:00:00Z"),
            listen("Song C", ["Artist Two"], "Album Y", "spotify:playlist:pl-123", "external_device", "2026-11-10T09:00:00Z"),
            listen("Old Gem", ["Artist Three"], "Album Z", "spotify:album:album-z", "external_device", "2026-10-01T09:00:00Z", listened=150000),
            listen("Podcast", ["Host"], "", "", "native_raw_list", "2026-11-11T09:00:00Z", kind="episode"),
        ]
        self.history.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
        self.db = self.root / "stats.sqlite"
        self.patch = mock.patch.object(stats, "db_path", return_value=self.db)
        self.patch.start()
        stats.refresh(self.history)

    def tearDown(self):
        self.patch.stop()
        self.temporary.cleanup()

    def test_overview_counts_contexts_sources_and_completion(self):
        data = insights.overview("all", now=NOW)
        labels = [context["label"] for context in data["contexts"]]
        self.assertIn("Album X", labels)
        self.assertIn("Playlist pl-123", labels)
        self.assertEqual(data["context_total"], 3)
        sources = {entry["source"]: entry["plays"] for entry in data["sources"]}
        self.assertEqual(sources["native_context"], 3)
        self.assertEqual(sources["external_device"], 2)
        self.assertGreater(data["completion"]["average"], 0)
        self.assertEqual(data["completion"]["measured"], 5)

    def test_recommendations_find_rediscover_deep_cuts_and_pairs(self):
        data = insights.recommendations("all", now=NOW)
        rediscover = {item["name"] for item in data["rediscover"]}
        self.assertIn("Song A", rediscover)
        deep = {item["name"] for item in data["deep_cuts"]}
        self.assertIn("Old Gem", deep)
        pairs = {(item["left"], item["right"]) for item in data["together"]}
        self.assertTrue(("Artist One", "Artist Two") in pairs or ("Artist Two", "Artist One") in pairs)
        self.assertTrue(data["new_artists"])

    def test_podcasts_stay_out_of_track_sections(self):
        data = insights.overview("all", now=NOW)
        self.assertTrue(all("Podcast" not in context["label"] for context in data["contexts"]))
        recs = insights.recommendations("all", now=NOW)
        self.assertTrue(all(item["name"] != "Podcast" for item in recs["deep_cuts"]))


if __name__ == "__main__":
    unittest.main()
