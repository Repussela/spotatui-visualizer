import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lyrics


def response(payload, content_type="application/json"):
    return (json.dumps(payload).encode(), content_type)


GENIUS_SEARCH = {
    "response": {
        "sections": [
            {
                "hits": [
                    {
                        "result": {
                            "title": "Baby Jose",
                            "artist_names": "Diego 900 (Ft. L'haine)",
                            "path": "/Diego-900-baby-jose-lyrics",
                            "url": "https://genius.com/Diego-900-baby-jose-lyrics",
                            "lyrics_state": "complete",
                            "instrumental": False,
                        }
                    }
                ]
            }
        ]
    }
}

GENIUS_PAGE = """
<html><body>
<div data-lyrics-container="true" class="Lyrics__Container">
  5 Contributors<br>Baby Jose Lyrics<br>Primera línea<br>
  <div>Segunda línea <span data-exclude-from-selection="true">anotación</span></div>
  [Coro]<br>Tercera línea
</div>
</body></html>
"""


class LyricsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "lyrics.json"
        self.memory = {}
        self.patchers = [
            mock.patch.object(lyrics, "MEMORY", self.memory),
            mock.patch.object(lyrics, "_cache_path", return_value=self.path),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_parse_lrc_handles_offsets_and_metadata(self):
        parsed = lyrics.parse_lrc(
            "[ar:Adele]\n"
            "[00:00.00]作词 : Adele\n"
            "[00:06.22]Hello, it's me\n"
            "[00:11.32][00:20.00]I was wondering\n"
        )
        self.assertEqual([line["time_ms"] for line in parsed], [6220, 11320, 20000])
        self.assertEqual(parsed[0]["text"], "Hello, it's me")
        self.assertEqual(parsed[-1]["text"], "I was wondering")

    def test_genius_search_and_page_are_parsed(self):
        with mock.patch.object(
            lyrics.netguard,
            "fetch",
            side_effect=[response(GENIUS_SEARCH), (GENIUS_PAGE.encode(), "text/html")],
        ) as fetch:
            result = lyrics.resolve(
                "Diego 900", "Baby Jose", source="genius"
            )
        self.assertIsNotNone(result)
        self.assertEqual(result["source"], "genius")
        self.assertFalse(result["synced"])
        self.assertEqual(
            [line["text"] for line in result["lines"]],
            ["Primera línea", "Segunda línea anotación", "Tercera línea"],
        )
        self.assertIn("genius.com", result["url"])
        self.assertEqual(fetch.call_count, 2)

    def test_genius_can_choose_another_match(self):
        search = {
            "response": {
                "sections": [
                    {
                        "hits": [
                            {
                                "result": {
                                    "title": "Baby Jose",
                                    "artist_names": "Diego 900",
                                    "path": "/first-lyrics",
                                    "url": "https://genius.com/first-lyrics",
                                }
                            },
                            {
                                "result": {
                                    "title": "Baby Jose (Remix)",
                                    "artist_names": "Diego 900",
                                    "path": "/second-lyrics",
                                    "url": "https://genius.com/second-lyrics",
                                }
                            },
                        ]
                    }
                ]
            }
        }
        page = (
            '<div data-lyrics-container="true">Remix line one<br>Remix line two</div>'
        ).encode()
        with mock.patch.object(
            lyrics.netguard, "fetch", side_effect=[response(search), (page, "text/html")]
        ) as fetch:
            result = lyrics.resolve(
                "Diego 900", "Baby Jose", source="genius", match=1
            )
        self.assertEqual(result["match"], 1)
        self.assertEqual(len(result["matches"]), 2)
        self.assertEqual(result["matches"][1]["title"], "Baby Jose (Remix)")
        self.assertIn("/second-lyrics", result["url"])
        self.assertIn("/second-lyrics", fetch.call_args_list[1].args[0])
        self.assertEqual([line["text"] for line in result["lines"]], ["Remix line one", "Remix line two"])

    def test_genius_rejects_a_weak_match(self):
        search = {
            "response": {
                "sections": [
                    {
                        "hits": [
                            {
                                "result": {
                                    "title": "Completely Different",
                                    "artist_names": "Someone Else",
                                    "path": "/other-lyrics",
                                }
                            }
                        ]
                    }
                ]
            }
        }
        with mock.patch.object(lyrics.netguard, "fetch", return_value=response(search)):
            self.assertIsNone(lyrics.resolve("Diego 900", "Baby Jose", source="genius"))

    def test_netease_returns_synced_lines(self):
        search = {
            "result": {
                "songs": [
                    {"id": 42, "name": "Hello", "artists": [{"name": "Adele"}]}
                ]
            }
        }
        lyric = {
            "lrc": {
                "lyric": (
                    "[00:00.00]作词 : Adele\n"
                    "[00:06.22]Hello, it's me\n"
                    "[00:11.32]I was wondering\n"
                )
            }
        }
        with mock.patch.object(
            lyrics.netguard, "fetch", side_effect=[response(search), response(lyric)]
        ):
            result = lyrics.resolve("Adele", "Hello", source="netease")
        self.assertIsNotNone(result)
        self.assertTrue(result["synced"])
        self.assertEqual(result["lines"][0]["time_ms"], 6220)
        self.assertEqual(result["lines"][1]["text"], "I was wondering")

    def test_lyrics_ovh_returns_plain_lines(self):
        payload = {"lyrics": "Hello\r\nIt's me\r\n\r\nI was wondering"}
        with mock.patch.object(lyrics.netguard, "fetch", return_value=response(payload)):
            result = lyrics.resolve("Adele", "Hello", source="lyrics.ovh")
        self.assertIsNotNone(result)
        self.assertFalse(result["synced"])
        self.assertEqual(
            [line["text"] for line in result["lines"]],
            ["Hello", "It's me", "I was wondering"],
        )

    def test_lrclib_prefers_synced_lines(self):
        payload = [
            {
                "id": 7,
                "trackName": "Hello",
                "artistName": "Adele",
                "duration": 295,
                "instrumental": False,
                "syncedLyrics": "[00:05.84]Hello\n[00:11.40]It's me",
                "plainLyrics": "Hello\nIt's me",
            }
        ]
        with mock.patch.object(lyrics.netguard, "fetch", return_value=response(payload)):
            result = lyrics.resolve(
                "Adele", "Hello", duration_ms=295000, source="lrclib"
            )
        self.assertIsNotNone(result)
        self.assertTrue(result["synced"])
        self.assertEqual(result["source"], "lrclib")
        self.assertEqual(result["lines"][0]["time_ms"], 5840)

    def test_cache_avoids_second_lookup(self):
        with mock.patch.object(
            lyrics.netguard,
            "fetch",
            side_effect=[response(GENIUS_SEARCH), (GENIUS_PAGE.encode(), "text/html")],
        ) as fetch:
            first = lyrics.resolve("Diego 900", "Baby Jose", source="genius")
            second = lyrics.resolve("Diego 900", "Baby Jose", source="genius")
            self.assertEqual(first, second)
            self.assertEqual(fetch.call_count, 2)
            # A fresh process reads the disk entry without hitting the network.
            lyrics.MEMORY.clear()
            third = lyrics.resolve("Diego 900", "Baby Jose", source="genius")
            self.assertEqual(first, third)
            self.assertEqual(fetch.call_count, 2)

    def test_missing_artist_or_title_never_calls_the_network(self):
        with mock.patch.object(lyrics.netguard, "fetch") as fetch:
            self.assertIsNone(lyrics.resolve("", "Hello"))
            self.assertIsNone(lyrics.resolve("Adele", ""))
            self.assertIsNone(lyrics.resolve("", ""))
            fetch.assert_not_called()

    def test_unknown_source_falls_back_to_auto(self):
        with mock.patch.object(
            lyrics, "PROVIDERS", {"genius": lambda *args: {"source": "genius", "synced": False, "lines": [{"time_ms": 0, "text": "x"}]}}
        ), mock.patch.object(
            lyrics, "AUTO_ORDER", ("genius",)
        ):
            result = lyrics.resolve("A", "B", source="unknown")
        self.assertEqual(result["source"], "genius")


if __name__ == "__main__":
    unittest.main()
