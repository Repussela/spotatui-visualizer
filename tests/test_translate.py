import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import translate


def response(text):
    return (
        json.dumps([[ [text, "source", None, None, 3] ], None, "en"]).encode(),
        "application/json",
    )


class TranslateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.memory = {}
        self.patcher = mock.patch.object(translate, "MEMORY", self.memory)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.path_patcher = mock.patch.object(
            translate,
            "_cache_path",
            return_value=Path(self.temporary.name) / "translations.json",
        )
        self.path_patcher.start()
        self.addCleanup(self.path_patcher.stop)

    def test_translates_lines_in_order(self):
        with mock.patch.object(
            translate.netguard, "fetch", return_value=response("hola\nmundo")
        ):
            self.assertEqual(
                translate.translate_lines(["hello", "world"], "es"),
                ["hola", "mundo"],
            )

    def test_blank_and_instrumental_lines_are_preserved(self):
        with mock.patch.object(
            translate.netguard, "fetch", return_value=response("hola\nmundo")
        ) as fetch:
            result = translate.translate_lines(["hello", "", "♪", "world"], "es")
        self.assertEqual(result, ["hola", "", "♪", "mundo"])
        self.assertIn("hello%0Aworld", fetch.call_args.args[0])

    def test_line_boundary_change_falls_back_to_single_lines(self):
        with mock.patch.object(
            translate.netguard,
            "fetch",
            side_effect=[response("hola mundo"), response("hola"), response("mundo")],
        ) as fetch:
            result = translate.translate_lines(["hello", "world"], "es")
        self.assertEqual(result, ["hola", "mundo"])
        self.assertEqual(fetch.call_count, 3)

    def test_rejects_unknown_target_and_empty_lines(self):
        with mock.patch.object(translate.netguard, "fetch") as fetch:
            self.assertIsNone(translate.translate_lines(["hello"], "xx"))
            self.assertIsNone(translate.translate_lines([], "es"))
            self.assertIsNone(translate.translate_lines(["x"] * 601, "es"))
            fetch.assert_not_called()

    def test_romanization_preserves_mapping_and_headers(self):
        def roman(text):
            return (
                json.dumps([[ [None, None, None, text] ], None, "ja"]).encode(),
                "application/json",
            )
        with mock.patch.object(
            translate.netguard,
            "fetch",
            side_effect=[roman("Kimi no namae"), roman("Yogaakeru made")],
        ) as fetch:
            result = translate.romanize_lines(
                ["君の名前", "[Coro]", "夜が明けるまで"]
            )
        self.assertEqual(result, ["Kimi no namae", "[Coro]", "Yogaakeru made"])
        self.assertEqual(fetch.call_count, 2)

    def test_section_headers_are_kept_untranslated(self):
        with mock.patch.object(
            translate.netguard, "fetch", return_value=response("hola")
        ) as fetch:
            result = translate.translate_lines(["[Verse 1]", "hello"], "es")
        self.assertEqual(result, ["[Verse 1]", "hola"])
        self.assertIn("hello", fetch.call_args.args[0])
        self.assertNotIn("Verse", fetch.call_args.args[0])

    def test_translation_is_cached_per_line(self):
        with mock.patch.object(
            translate.netguard, "fetch", return_value=response("hola")
        ) as fetch:
            self.assertEqual(translate.translate_lines(["hello"], "es"), ["hola"])
            self.assertEqual(translate.translate_lines(["hello"], "es"), ["hola"])
        self.assertEqual(fetch.call_count, 1)


if __name__ == "__main__":
    unittest.main()
