import json
import unittest
from unittest import mock

import art


def response(results):
    return (json.dumps({"results": results}).encode(), "application/json")


class ArtTests(unittest.TestCase):
    def setUp(self):
        self.memory = {}
        self.patch_memory = mock.patch.object(art, "MEMORY", self.memory)
        self.patch_disk = mock.patch.object(art, "_load", return_value={})
        self.patch_save = mock.patch.object(art, "_save")
        self.patch_memory.start()
        self.patch_disk.start()
        self.patch_save.start()

    def tearDown(self):
        self.patch_memory.stop()
        self.patch_disk.stop()
        self.patch_save.stop()

    def test_track_artwork_is_upscaled(self):
        payload = response(
            [
                {
                    "trackName": "Set Fire to the Rain",
                    "artistName": "Adele",
                    "artworkUrl100": "https://is1.example/cover/100x100bb.jpg",
                }
            ]
        )
        with mock.patch.object(art.netguard, "fetch", return_value=payload) as fetch:
            url = art.lookup("track", "Set Fire to the Rain", "Adele")
            self.assertEqual(url, "https://is1.example/cover/600x600bb.jpg")
            self.assertEqual(fetch.call_count, 1)
            art.lookup("track", "Set Fire to the Rain", "Adele")
            self.assertEqual(fetch.call_count, 1, "second lookup must hit the cache")

    def test_album_requires_a_close_match(self):
        payload = response(
            [
                {
                    "collectionName": "Completely Different",
                    "artistName": "Someone",
                    "artworkUrl100": "https://is1.example/x/100x100bb.jpg",
                }
            ]
        )
        with mock.patch.object(art.netguard, "fetch", return_value=payload):
            self.assertIsNone(art.lookup("album", "21", "Adele"))

    def test_artist_falls_back_to_album_art(self):
        payload = response(
            [
                {
                    "collectionName": "21",
                    "artistName": "Adele",
                    "artworkUrl100": "https://is1.example/a/100x100bb.jpg",
                }
            ]
        )
        with mock.patch.object(art.netguard, "fetch", return_value=payload):
            self.assertEqual(
                art.lookup("artist", "Adele"),
                "https://is1.example/a/600x600bb.jpg",
            )


    def test_artist_uses_a_real_deezer_photo(self):
        payload = (
            json.dumps(
                {
                    "data": [
                        {
                            "name": "Adele",
                            "picture_xl": "https://cdn-images.dzcdn.net/x/1000x1000.jpg",
                        }
                    ]
                }
            ).encode(),
            "application/json",
        )
        with mock.patch.object(art.netguard, "fetch", return_value=payload):
            self.assertEqual(
                art.lookup("artist", "Adele"),
                "https://cdn-images.dzcdn.net/x/1000x1000.jpg",
            )

    def test_track_falls_back_to_deezer_when_itunes_misses(self):
        itunes = response([])
        deezer = (
            json.dumps(
                {
                    "data": [
                        {
                            "title": "London Trippin",
                            "artist": {"name": "Leo Lucadamo"},
                            "album": {
                                "cover_xl": "https://cdn-images.dzcdn.net/x/1000x1000.jpg"
                            },
                        }
                    ]
                }
            ).encode(),
            "application/json",
        )
        with mock.patch.object(
            art.netguard, "fetch", side_effect=[itunes, deezer]
        ):
            self.assertEqual(
                art.lookup("track", "London Trippin", "Leo Lucadamo"),
                "https://cdn-images.dzcdn.net/x/1000x1000.jpg",
            )

    def test_missing_network_is_not_an_error(self):
        with mock.patch.object(art.netguard, "fetch", return_value=None):
            self.assertIsNone(art.lookup("track", "Anything", "Anyone"))


if __name__ == "__main__":
    unittest.main()
