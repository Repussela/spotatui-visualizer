import tempfile
import unittest
from pathlib import Path
from unittest import mock

import spotatui_info


class SpotatuiInfoTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "config.yml"
        self.patcher = mock.patch.object(
            spotatui_info, "config_path", return_value=self.path
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        spotatui_info.CACHE_AT = 0
        spotatui_info.CACHE_MTIME = -1

    def test_reads_soloist_engine_and_quality(self):
        self.path.write_text(
            "theme:\n  active: cyan\n"
            "behavior:\n"
            "  playback_engine: soloist\n"
            "  soloist_audio_quality: lossless\n"
            "  streaming_device_name: \"Salón\"\n"
            "  other: value\n",
            "utf-8",
        )
        self.assertEqual(
            spotatui_info.read(),
            {"engine": "soloist", "quality": "lossless", "device_name": "Salón"},
        )

    def test_missing_file_is_not_an_error(self):
        self.assertEqual(spotatui_info.read(), {})

    def test_ignores_keys_outside_behavior(self):
        self.path.write_text(
            "other:\n  playback_engine: soloist\n"
            "behavior:\n  playback_engine: librespot\n",
            "utf-8",
        )
        self.assertEqual(spotatui_info.read()["engine"], "librespot")


if __name__ == "__main__":
    unittest.main()
