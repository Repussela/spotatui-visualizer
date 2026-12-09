import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import video

PAGE = b"""
<html><script>
var data = {"contents":[
  {"videoRenderer":{"videoId":"AAAAAAAAAAA","title":{"runs":[{"text":"First lyric video"}]}}},
  {"videoRenderer":{"videoId":"BBBBBBBBBBB","title":{"runs":[{"text":"Second lyric video"}]}}}
]};
</script></html>
"""


class VideoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.old_cache = os.environ.get("XDG_CACHE_HOME")
        os.environ["XDG_CACHE_HOME"] = str(Path(self.temp.name) / "cache")
        self.addCleanup(self.restore_cache)
        video.MEMORY.clear()

    def restore_cache(self):
        if self.old_cache is None:
            os.environ.pop("XDG_CACHE_HOME", None)
        else:
            os.environ["XDG_CACHE_HOME"] = self.old_cache

    def test_lookup_returns_candidates_and_embed_url(self):
        with mock.patch.object(
            video.netguard, "fetch", return_value=(PAGE, "text/html")
        ) as fetch:
            found = video.lookup("Artist", "Title")
        self.assertIsNotNone(found)
        self.assertEqual(found["id"], "AAAAAAAAAAA")
        self.assertIn("/embed/AAAAAAAAAAA", found["embed_url"])
        self.assertIn("mute=1", found["embed_url"])
        self.assertIn("youtube-nocookie.com", found["embed_url"])
        self.assertIn("loop=1", found["embed_url"])
        self.assertEqual(found["thumbnail_url"], "https://i.ytimg.com/vi/AAAAAAAAAAA/hqdefault.jpg")
        self.assertEqual(
            [item["id"] for item in found["candidates"]],
            ["AAAAAAAAAAA", "BBBBBBBBBBB"],
        )
        self.assertIn("Artist Title lyrics", found["query"])
        self.assertEqual(fetch.call_count, 1)

    def test_lookup_is_cached(self):
        with mock.patch.object(
            video.netguard, "fetch", return_value=(PAGE, "text/html")
        ) as fetch:
            first = video.lookup("Artist", "Title")
            second = video.lookup("Artist", "Title")
        self.assertEqual(first, second)
        self.assertEqual(fetch.call_count, 1)

    def test_lookup_without_results_returns_none(self):
        with mock.patch.object(
            video.netguard, "fetch", return_value=(b"<html>No videos</html>", "text/html")
        ):
            self.assertIsNone(video.lookup("Artist", "Title"))
        self.assertIsNone(video.lookup("", ""))

    def test_empty_or_failed_fetch_returns_none(self):
        with mock.patch.object(video.netguard, "fetch", return_value=None):
            self.assertIsNone(video.lookup("Artist", "Title"))


if __name__ == "__main__":
    unittest.main()
