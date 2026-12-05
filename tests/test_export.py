import unittest

import export


def sample_payload() -> dict:
    return {
        "period": "year",
        "generated_at": "2026-11-27T04:00:00+01:00",
        "total_ms": 135_000_000,
        "total_plays": 800,
        "unique_tracks": 100,
        "unique_artists": 20,
        "unique_albums": 10,
        "skip_rate": 0.08,
        "new_artists": 5,
        "busiest_day": {"date": "2026-11-23", "plays": 256},
        "busiest_hour": {"hour": 17, "plays": 62},
        "longest_streak": {"days": 7, "start": "2026-11-21", "end": "2026-11-27"},
        "top_tracks": [{"name": "<script>alert(1)</script>", "plays": 3}],
        "top_artists": [{"name": "Adele", "plays": 9}],
        "top_albums": [],
        "on_this_day": [{"year": 2025, "tracks": ["Old song"]}],
    }


class ExportTests(unittest.TestCase):
    def test_html_escapes_user_text_and_shows_totals(self):
        page = export.render_html(sample_payload(), [{"title": "<b>Logro</b>"}])
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("&lt;b&gt;Logro&lt;/b&gt;", page)
        self.assertIn("37 h 30 min", page)
        self.assertIn("Tu 2026 en Spotatui", page)
        self.assertIn("256 escuchas", page)

    def test_html_handles_an_empty_recap(self):
        page = export.render_html({"period": "30d", "total_ms": 0}, [])
        self.assertIn("0 min", page)
        self.assertIn("Sin datos", page)
        self.assertNotIn("None", page)

    def test_html_has_no_scripts(self):
        page = export.render_html(sample_payload(), [])
        self.assertNotIn("<script", page.lower())


if __name__ == "__main__":
    unittest.main()
