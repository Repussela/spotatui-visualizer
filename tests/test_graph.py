import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import graph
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


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        rows = [
            listen("Song A", ["Artist One"], "Album X", "spotify:album:album-x", "native_context", "2026-11-01T20:00:00Z"),
            listen("Song B", ["Artist Two"], "Album X", "spotify:album:album-x", "native_context", "2026-11-01T20:05:00Z"),
            listen("Song A", ["Artist One"], "Album X", "spotify:album:album-x", "native_context", "2026-11-02T20:00:00Z"),
            listen("Song C", ["Artist Two"], "Album Y", "spotify:playlist:pl-123", "external_device", "2026-11-10T09:00:00Z"),
            listen("Old Gem", ["Artist Three"], "Album Z", "spotify:album:album-z", "external_device", "2026-10-01T09:00:00Z"),
            listen("Podcast", ["Host"], "", "", "native_raw_list", "2026-11-11T09:00:00Z", kind="episode"),
        ]
        history = self.root / "listens.jsonl"
        history.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
        self.patch = mock.patch.object(
            stats, "db_path", return_value=self.root / "stats.sqlite"
        )
        self.patch.start()
        stats.refresh(history)

    def tearDown(self):
        self.patch.stop()
        self.temporary.cleanup()

    def test_graph_has_nodes_and_local_edges(self):
        data = graph.build("all", now=NOW)
        types = {node["type"] for node in data["nodes"]}
        self.assertEqual(types, {"artist", "album", "track", "context"})
        ids = {node["id"] for node in data["nodes"]}
        self.assertTrue(all(edge["source"] in ids and edge["target"] in ids for edge in data["edges"]))
        kinds = {edge["kind"] for edge in data["edges"]}
        self.assertIn("track", kinds)
        self.assertIn("album", kinds)
        self.assertIn("together", kinds)
        self.assertIn("context", kinds)
        self.assertFalse(any(edge["source"] == edge["target"] for edge in data["edges"]))

    def test_graph_excludes_podcasts_from_contexts_and_tracks(self):
        data = graph.build("all", now=NOW)
        labels = {node["label"] for node in data["nodes"]}
        self.assertNotIn("Podcast", labels)
        self.assertNotIn("Podcast", {node.get("album") for node in data["nodes"]})

    def test_graph_includes_local_recommendations(self):
        data = graph.build("all", now=NOW)
        recommended = [node for node in data["nodes"] if node.get("recommended")]
        self.assertTrue(recommended)
        labels = {node["label"] for node in recommended}
        self.assertIn("Old Gem", labels)
        old_gem = next(node for node in recommended if node["label"] == "Old Gem")
        self.assertEqual(old_gem["type"], "track")
        self.assertIn("una vez", old_gem["reason"])
        ids = {node["id"] for node in data["nodes"]}
        self.assertTrue(
            all(
                edge["source"] in ids and edge["target"] in ids
                for edge in data["edges"]
            )
        )

    def test_related_results_are_connected_to_their_seed(self):
        nodes = graph.related(
            [
                {"name": "Nueva Artista", "seed": "Artist One", "image_url": "https://x/y.jpg"},
                {"name": "Nueva Artista", "seed": "Artist Two"},
            ]
        )
        self.assertEqual(len(nodes["nodes"]), 1)
        node = nodes["nodes"][0]
        self.assertTrue(node["recommended"])
        self.assertEqual(node["reason"], "Relacionado con Artist One")
        self.assertEqual(nodes["edges"][0]["source"], "artist:artist one")
        self.assertEqual(nodes["edges"][0]["kind"], "related")

    def test_unknown_period_is_rejected(self):
        with self.assertRaises(ValueError):
            graph.build("decade", now=NOW)


if __name__ == "__main__":
    unittest.main()
