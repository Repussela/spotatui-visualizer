import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import related


def response(payload):
    return (json.dumps(payload).encode(), "application/json")


class RelatedTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "related.json"
        self.memory = {}
        self.patchers = [
            mock.patch.object(related, "MEMORY", self.memory),
            mock.patch.object(related, "_cache_path", return_value=self.path),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_related_artists_are_cleaned_and_cached(self):
        search = response({"data": [{"id": 42, "name": "Diego 900"}]})
        found = response(
            {
                "data": [
                    {"name": "Nsqk", "picture_xl": "https://img/nsqk.jpg"},
                    {"name": "ABHIR", "picture_big": "https://img/abhir.jpg"},
                    {"name": "Nsqk", "picture_xl": "https://img/dupe.jpg"},
                    {"name": "   ", "picture_xl": "https://img/blank.jpg"},
                ]
            }
        )
        with mock.patch.object(
            related.netguard, "fetch", side_effect=[search, found]
        ) as fetch:
            artists = related.related_for("Diego 900")
            self.assertEqual(
                artists,
                [
                    {"name": "Nsqk", "image_url": "https://img/nsqk.jpg"},
                    {"name": "ABHIR", "image_url": "https://img/abhir.jpg"},
                ],
            )
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(related.related_for("Diego 900"), artists)
            self.assertEqual(fetch.call_count, 2, "cached lookups skip the network")
        self.assertTrue(self.path.exists())

    def test_a_weak_seed_match_is_ignored(self):
        search = response({"data": [{"id": 7, "name": "Completely Different"}]})
        with mock.patch.object(related.netguard, "fetch", return_value=search):
            self.assertEqual(related.related_for("Diego 900"), [])

    def test_network_failures_are_not_cached(self):
        with mock.patch.object(related.netguard, "fetch", return_value=None):
            self.assertEqual(related.related_for("Diego 900"), [])
            self.assertEqual(related.MEMORY, {})
            self.assertFalse(self.path.exists())

    def test_for_artists_interleaves_and_deduplicates(self):
        groups = {
            "A": [
                {"name": "One", "image_url": ""},
                {"name": "Shared", "image_url": ""},
            ],
            "B": [
                {"name": "Shared", "image_url": ""},
                {"name": "Two", "image_url": ""},
            ],
        }
        with mock.patch.object(
            related, "related_for", side_effect=lambda seed: groups.get(seed, [])
        ):
            merged = related.for_artists(["A", "B"])
        self.assertEqual([item["name"] for item in merged], ["One", "Shared", "Two"])
        self.assertEqual([item["seed"] for item in merged], ["A", "B", "B"])

    def test_for_artists_without_seeds(self):
        self.assertEqual(related.for_artists([]), [])
        self.assertEqual(related.for_artists(["", "  "]), [])


if __name__ == "__main__":
    unittest.main()
