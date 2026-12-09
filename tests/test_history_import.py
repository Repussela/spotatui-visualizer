import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import history_import
import stats


def write_json(path: Path, payload) -> None:
    path.write_text(json.dumps(payload), "utf-8")


class HistoryImportTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.import_dir = self.root / "import"
        self.import_dir.mkdir()
        self.patcher = mock.patch.object(
            stats, "db_path", return_value=self.root / "stats.sqlite"
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_preview_and_commit_extended_history(self):
        write_json(
            self.import_dir / "Streaming_History_Audio_2026.json",
            [
                {
                    "ts": "2026-01-01T10:00:00Z",
                    "ms_played": 200000,
                    "master_metadata_track_name": "Canción",
                    "master_metadata_album_artist_name": "Artista",
                    "master_metadata_album_album_name": "Disco",
                    "spotify_track_uri": "spotify:track:abc",
                },
                {
                    "ts": "2026-01-01T11:00:00Z",
                    "ms_played": 120000,
                    "episode_name": "Episodio",
                    "episode_show_name": "Podcast",
                    "spotify_episode_uri": "spotify:episode:def",
                },
            ],
        )
        preview = history_import.preview(self.import_dir)
        self.assertEqual(preview["total"], 2)
        self.assertEqual(preview["music"], 1)
        self.assertEqual(preview["episodes"], 1)
        self.assertEqual(preview["importable"], 2)
        self.assertEqual(preview["duplicates"], 0)
        self.assertEqual(preview["total_ms"], 320000)

        committed = history_import.commit(self.import_dir)
        self.assertEqual(committed["imported"], 2)
        self.assertEqual(committed["duplicates"], 0)

        second = history_import.preview(self.import_dir)
        self.assertEqual(second["importable"], 0)
        self.assertEqual(second["duplicates"], 2)

    def test_basic_music_and_podcast_files(self):
        write_json(
            self.import_dir / "StreamingHistory_music_0.json",
            [
                {
                    "endTime": "2026-02-03 18:04",
                    "artistName": "Adele",
                    "trackName": "Hello",
                    "msPlayed": 300000,
                }
            ],
        )
        write_json(
            self.import_dir / "StreamingHistory_podcast_0.json",
            [
                {
                    "endTime": "2026-02-04 09:30",
                    "podcastName": "Un podcast",
                    "episodeName": "Capítulo 1",
                    "msPlayed": 60000,
                }
            ],
        )
        preview = history_import.preview(self.import_dir)
        self.assertEqual(preview["total"], 2)
        self.assertEqual(preview["music"], 1)
        self.assertEqual(preview["episodes"], 1)
        self.assertEqual(preview["importable"], 2)

    def test_zip_with_multiple_files_and_duplicate_entries(self):
        record = {
            "ts": "2026-03-01T08:00:00Z",
            "ms_played": 90000,
            "master_metadata_track_name": "Same",
            "master_metadata_album_artist_name": "Artist",
            "spotify_track_uri": "spotify:track:same",
        }
        archive = self.import_dir / "history.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("a.json", json.dumps([record]))
            zf.writestr("b.json", json.dumps([record]))
            zf.writestr("readme.txt", "not json")
        preview = history_import.preview(self.import_dir)
        self.assertEqual(preview["total"], 2)
        self.assertEqual(preview["importable"], 1)
        self.assertEqual(preview["duplicates"], 1)

    def test_ignores_unrelated_json(self):
        write_json(self.import_dir / "YourLibrary.json", {"tracks": []})
        with self.assertRaises(history_import.ImportError):
            history_import.preview(self.import_dir)

    def test_empty_directory_is_an_error(self):
        with self.assertRaises(history_import.ImportError):
            history_import.preview(self.import_dir)

    def test_summary_insert_and_existing_keys(self):
        record = history_import._normalise(
            started=history_import._basic_timestamp("2026-01-01 10:00"),
            listened_ms=5000,
            title="Short",
            artists=["A"],
            album="",
            item_kind="track",
            item_uri="",
            source="spotify-import-basic",
        )
        assert record is not None
        inserted, duplicates = stats.insert_records([record])
        self.assertEqual((inserted, duplicates), (1, 0))
        self.assertIn(record["dedup_key"], stats.existing_dedup_keys())
        inserted, duplicates = stats.insert_records([record])
        self.assertEqual((inserted, duplicates), (0, 1))


if __name__ == "__main__":
    unittest.main()
