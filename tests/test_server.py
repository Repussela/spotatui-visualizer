import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
import urllib.parse
import urllib.request
from urllib.request import Request, urlopen

import server


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


class BridgeServerTests(unittest.TestCase):
    def setUp(self):
        with server.LOCK:
            server.STATE.clear()
            server.STATE.update(
                track=None,
                is_playing=False,
                progress_ms=0,
                duration_ms=0,
                lyrics={"status": "not_started", "synced": False, "lines": []},
                updated_at_ms=0,
            )
            server.COVER_CACHE.clear()
        with server.COMMAND_LOCK:
            server.COMMANDS.clear()
        with server.PLAYER_LOCK:
            server.PLAYER.clear()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.httpd.server_port}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=1)

    def get(self, path, token=True):
        headers = {"X-Visualizer-Token": server.TOKEN} if token else {}
        return urlopen(Request(self.base_url + path, headers=headers), timeout=2)

    def post(self, path, payload, token=True):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-Visualizer-Token"] = server.TOKEN
        request = Request(
            self.base_url + path,
            data=json.dumps(payload).encode(),
            headers=headers,
            method="POST",
        )
        return urlopen(request, timeout=2)

    def test_serves_visualizer_page(self):
        with self.get("/") as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"Spotatui Visualizer", response.read())

    def test_serves_the_page_with_a_query_string(self):
        with self.get("/?mode=karaoke") as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"Spotatui Visualizer", response.read())

    def test_page_has_the_mode_picker_and_two_cover_layers(self):
        with self.get("/") as response:
            page = response.read()
        self.assertIn(b'id="mode-select"', page)
        self.assertIn(b'id="cover-a"', page)
        self.assertIn(b'id="cover-b"', page)

    def test_api_requires_the_local_token(self):
        for path in (
            "/api/state",
            "/api/config",
            "/api/cover?url=https://example.com/x.png",
            "/api/command",
            "/api/player",
            "/api/lyrics?artist=A&title=B",
            "/api/graph?period=30d",
            "/api/graph/related?period=30d",
            "/api/video?title=Song&artist=Artist",
        ):
            with self.subTest(path=path):
                with self.assertRaises(HTTPError) as raised:
                    self.get(path, token=False)
                self.assertEqual(raised.exception.code, 401)
                raised.exception.close()

    def test_health_and_version_are_public(self):
        with self.get("/api/health", token=False) as response:
            self.assertTrue(json.load(response)["ok"])
        with self.get("/api/version", token=False) as response:
            body = json.load(response)
        self.assertEqual(body["bridge_version"], 1)
        self.assertTrue(body["token_required"])

    def test_accepts_playback_and_lyrics_from_plugin(self):
        payload = {
            "bridge_version": 1,
            "track": {
                "uri": "spotify:track:test",
                "title": "The Nights",
                "artists": ["Avicii"],
                "album": "Stories",
                "duration_ms": 210000,
                "cover_url": "https://images.example/cover.jpg",
            },
            "is_playing": True,
            "progress_ms": 12000,
            "lyrics": {
                "status": "found",
                "synced": True,
                "source": "lrclib",
                "lines": [{"time_ms": 10000, "text": "Test lyric line"}],
            },
        }
        with self.post("/api/state", payload) as response:
            self.assertTrue(json.load(response)["ok"])

        with self.get("/api/state") as response:
            state = json.load(response)["state"]
        self.assertTrue(state["bridge_connected"])
        self.assertEqual(state["track"]["title"], "The Nights")
        self.assertEqual(state["lyrics"]["source"], "lrclib")

    def test_config_round_trip_clamps_values(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.json"
            with mock.patch.object(server, "config_path", return_value=path):
                with self.get("/api/config") as response:
                    body = json.load(response)
                self.assertFalse(body["stored"])
                self.assertEqual(body["config"]["mode"], "cover")

                saved = {"mode": "karaoke", "lyricLines": 99, "intensity": -5, "offsets": {"a": 9000}}
                with self.post("/api/config", saved) as response:
                    stored = json.load(response)["config"]
                self.assertEqual(stored["mode"], "karaoke")
                self.assertEqual(stored["lyricLines"], 14)
                self.assertEqual(stored["intensity"], 0)
                self.assertEqual(stored["offsets"]["a"], 2000)

                with self.get("/api/config") as response:
                    body = json.load(response)
                self.assertTrue(body["stored"])
                self.assertEqual(body["config"]["mode"], "karaoke")



    def post_file(self, path, data, filename, token=True, session=None):
        headers = {
            "Content-Type": "application/octet-stream",
            "X-File-Name": urllib.parse.quote(filename),
        }
        if token:
            headers["X-Visualizer-Token"] = server.TOKEN
        suffix = f"?session={session}" if session else ""
        request = Request(
            self.base_url + path + suffix,
            data=data,
            headers=headers,
            method="POST",
        )
        return urlopen(request, timeout=2)

    def test_import_upload_preview_commit_and_cancel(self):
        import history_import

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "imports"
            db = Path(temporary) / "stats.sqlite"
            payload = json.dumps(
                [
                    {
                        "ts": "2026-01-01T10:00:00Z",
                        "ms_played": 200000,
                        "master_metadata_track_name": "Song",
                        "master_metadata_album_artist_name": "Artist",
                        "spotify_track_uri": "spotify:track:abc",
                    }
                ]
            ).encode()
            with mock.patch.object(
                server, "imports_root", return_value=root
            ), mock.patch.object(server.stats, "db_path", return_value=db):
                with self.post_file(
                    "/api/import/upload", payload, "history.json"
                ) as response:
                    body = json.load(response)
                session = body["session"]
                self.assertEqual(body["files"], 1)
                with self.get(f"/api/import/preview?session={session}") as response:
                    preview = json.load(response)
                self.assertEqual(preview["total"], 1)
                self.assertEqual(preview["importable"], 1)
                with self.post(
                    "/api/import/commit", {"session": session}
                ) as response:
                    committed = json.load(response)
                self.assertEqual(committed["imported"], 1)
                with self.assertRaises(HTTPError) as raised:
                    self.get(f"/api/import/preview?session={session}")
                self.assertEqual(raised.exception.code, 400)
                raised.exception.close()
                # Uploading a second file, then cancelling, removes the session.
                with self.post_file(
                    "/api/import/upload", payload, "second.json"
                ) as response:
                    second = json.load(response)["session"]
                with self.post("/api/import/cancel", {"session": second}) as response:
                    self.assertTrue(json.load(response)["ok"])
                self.assertFalse((root / second).exists())

    def test_import_rejects_bad_names_and_missing_sessions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "imports"
            with mock.patch.object(server, "imports_root", return_value=root):
                with self.assertRaises(HTTPError) as raised:
                    self.post_file("/api/import/upload", b"{}", "history.txt")
                self.assertEqual(raised.exception.code, 400)
                raised.exception.close()
                with self.assertRaises(HTTPError) as raised:
                    self.get("/api/import/preview?session=not-a-session")
                self.assertEqual(raised.exception.code, 400)
                raised.exception.close()
                with self.assertRaises(HTTPError) as raised:
                    self.post_file(
                        "/api/import/upload", b"{}", "history.json", token=False
                    )
                self.assertEqual(raised.exception.code, 401)
                raised.exception.close()

    def test_lyrics_fallback_endpoint(self):
        found = {
            "source": "genius",
            "url": "https://genius.com/x",
            "synced": False,
            "lines": [{"time_ms": 0, "text": "Línea"}],
        }
        with mock.patch.object(
            server.lyrics, "resolve", return_value=found
        ) as resolve:
            with self.get(
                "/api/lyrics?artist=Diego%20900&title=Baby%20Jose"
                "&album=%C3%81lbum&duration_ms=200000&source=genius"
            ) as response:
                body = json.load(response)
            self.assertTrue(body["available"])
            self.assertEqual(body["source"], "genius")
            self.assertEqual(body["lines"][0]["text"], "Línea")
            resolve.assert_called_once_with(
                "Diego 900", "Baby Jose", "Álbum", 200000, "genius", 0
            )
        with mock.patch.object(
            server.lyrics, "resolve", return_value=None
        ) as lookup:
            with self.get("/api/lyrics?artist=A&title=B&match=2") as response:
                self.assertFalse(json.load(response)["available"])
            lookup.assert_called_with("A", "B", "", 0, "auto", 2)
        with self.assertRaises(HTTPError) as raised:
            self.get("/api/lyrics?artist=A")
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()
        with self.assertRaises(HTTPError) as raised:
            self.get("/api/lyrics?artist=A&title=B&match=99")
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()
        with self.assertRaises(HTTPError) as raised:
            self.get("/api/lyrics?artist=A&title=B&source=nope")
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_translate_endpoint_and_validation(self):
        with mock.patch.object(
            server.translate, "translate_lines", return_value=["hola", "mundo"]
        ) as translate:
            with self.post(
                "/api/translate", {"target": "es", "lines": ["hello", "world"]}
            ) as response:
                body = json.load(response)
            self.assertTrue(body["available"])
            self.assertEqual(body["lines"], ["hola", "mundo"])
            translate.assert_called_once_with(["hello", "world"], "es")
        with mock.patch.object(server.translate, "translate_lines", return_value=None):
            with self.post(
                "/api/translate", {"target": "es", "lines": ["hello"]}
            ) as response:
                self.assertFalse(json.load(response)["available"])
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/translate", {"target": "xx", "lines": ["hello"]})
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/translate", {"target": "es", "lines": []})
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()
        with self.assertRaises(HTTPError) as raised:
            self.post(
                "/api/translate", {"target": "es", "lines": ["hello"]}, token=False
            )
        self.assertEqual(raised.exception.code, 401)
        raised.exception.close()

    def test_state_reports_the_spotatui_engine(self):
        with mock.patch.object(
            server.spotatui_info,
            "read",
            return_value={
                "engine": "soloist",
                "quality": "lossless",
                "device_name": "Salón",
            },
        ):
            with self.get("/api/state") as response:
                self.assertEqual(json.load(response)["engine"]["engine"], "soloist")

    def test_config_accepts_player_and_lyrics_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.json"
            with mock.patch.object(server, "config_path", return_value=path):
                saved = {
                    "mode": "player",
                    "externalLyrics": False,
                    "lyricsSource": "genius",
                    "fontFamily": "serif",
                    "fontScale": 1.2,
                    "flowVideo": False,
                }
                with self.post("/api/config", saved) as response:
                    stored = json.load(response)["config"]
                self.assertEqual(stored["mode"], "player")
                self.assertFalse(stored["externalLyrics"])
                self.assertEqual(stored["lyricsSource"], "genius")
                self.assertEqual(stored["fontFamily"], "serif")
                self.assertEqual(stored["fontScale"], 1.2)
                self.assertFalse(stored["flowVideo"])
                with self.post(
                    "/api/config", {"lyricsSource": "not-a-source"}
                ) as response:
                    stored = json.load(response)["config"]
                self.assertEqual(stored["lyricsSource"], "auto")

    def test_art_endpoint_redirects_to_itunes_and_requires_the_token(self):
        with mock.patch.object(
            server.art, "lookup", return_value="https://is1.example/600.jpg"
        ):
            opener = urllib.request.build_opener(_NoRedirect)
            request = Request(
                self.base_url + "/api/art?type=track&name=X&artist=Y",
                headers={"X-Visualizer-Token": server.TOKEN},
            )
            with self.assertRaises(HTTPError) as raised:
                opener.open(request, timeout=2)
            self.assertEqual(raised.exception.code, 302)
            self.assertEqual(
                raised.exception.headers.get("Location"), "https://is1.example/600.jpg"
            )
            raised.exception.close()
        with self.assertRaises(HTTPError) as raised:
            self.get("/api/art?type=track&name=X", token=False)
        self.assertEqual(raised.exception.code, 401)
        raised.exception.close()

    def test_art_endpoint_returns_a_transparent_pixel_without_match(self):
        with mock.patch.object(server.art, "lookup", return_value=None):
            with self.get("/api/art?type=track&name=X") as response:
                self.assertEqual(response.headers.get_content_type(), "image/png")
                self.assertEqual(response.read(), server.TRANSPARENT_PNG)

    def test_context_images_are_stored(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "images.json"
            with mock.patch.object(server, "context_images_path", return_value=path):
                with self.post(
                    "/api/context-images",
                    {"images": {"spotify:playlist:x": "https://img/x.jpg"}},
                ) as response:
                    self.assertEqual(json.load(response)["images"], 1)
                self.assertEqual(
                    json.loads(path.read_text("utf-8"))["spotify:playlist:x"],
                    "https://img/x.jpg",
                )
                with self.post(
                    "/api/context-images",
                    {"images": {"spotify:playlist:y": "file:///etc/passwd"}},
                ) as response:
                    self.assertEqual(json.load(response)["images"], 0)
                self.assertNotIn(
                    "spotify:playlist:y", json.loads(path.read_text("utf-8"))
                )

    def test_context_names_are_stored_and_used_by_insights(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "names.json"
            with mock.patch.object(server, "context_names_path", return_value=path):
                with self.post(
                    "/api/context-names",
                    {"names": {"spotify:playlist:x": "Mi lista"}},
                ) as response:
                    self.assertEqual(json.load(response)["names"], 1)
                self.assertEqual(
                    json.loads(path.read_text("utf-8"))["spotify:playlist:x"],
                    "Mi lista",
                )
                with mock.patch.object(server.stats, "refresh", return_value=0), mock.patch.object(
                    server.insights, "overview", return_value={}
                ) as overview, mock.patch.object(
                    server.insights, "recommendations", return_value={}
                ):
                    self.get("/api/insights?period=30d").read()
                self.assertEqual(
                    overview.call_args.kwargs["names"]["spotify:playlist:x"],
                    "Mi lista",
                )

    def test_context_names_reject_a_malformed_body(self):
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/context-names", {"names": []})
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_recap_export_html_and_json(self):
        payload = {"period": "year", "generated_at": "2026-11-27T00:00:00", "total_ms": 3_600_000}
        with mock.patch.object(server.stats, "refresh", return_value=0), mock.patch.object(
            server.recap, "build", return_value=payload
        ), mock.patch.object(server.recap, "achievements", return_value=[]):
            with self.get("/api/recap/export?period=year&format=html") as response:
                self.assertEqual(response.headers.get_content_type(), "text/html")
                self.assertIn(
                    'attachment; filename="spotatui-recap-year.html"',
                    response.headers.get("Content-Disposition", ""),
                )
                self.assertIn(b"Spotatui", response.read())
            with self.get("/api/recap/export?period=year&format=json") as response:
                self.assertEqual(response.headers.get_content_type(), "application/json")
                self.assertEqual(json.load(response)["period"], "year")
            with self.assertRaises(HTTPError) as raised:
                self.get("/api/recap/export?period=year&format=pdf")
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_insights_export_includes_related_artists(self):
        overview = {"artists": [{"name": "Diego 900"}, {"name": "Drake"}], "contexts": []}
        recs = {"rediscover": [], "deep_cuts": [], "new_artists": [], "together": []}
        found = [
            {"name": "Nsqk", "image_url": "", "seed": "Diego 900"},
        ]
        with mock.patch.object(server.stats, "refresh", return_value=0), mock.patch.object(
            server.insights, "overview", return_value=overview
        ), mock.patch.object(
            server.insights, "recommendations", return_value=dict(recs)
        ), mock.patch.object(
            server.related, "for_artists", return_value=found
        ) as lookup:
            with self.get("/api/insights/export?period=30d&format=json") as response:
                payload = json.load(response)
                self.assertEqual(payload["recommendations"]["related"], found)
            lookup.assert_called_once_with(["Diego 900", "Drake"])
            with self.get("/api/insights/export?period=30d&format=html") as response:
                self.assertIn(b"Nsqk", response.read())
            self.assertEqual(lookup.call_count, 2)

    def test_related_endpoint_uses_top_artists_and_validates_period(self):
        overview = {
            "artists": [
                {"name": "Diego 900"},
                {"name": "Nsqk"},
                {"name": ""},
                {"name": "ABHIR"},
            ]
        }
        found = [
            {"name": "Cresh K", "image_url": "", "seed": "Diego 900"},
        ]
        with mock.patch.object(server.stats, "refresh", return_value=0), mock.patch.object(
            server.insights, "overview", return_value=overview
        ), mock.patch.object(
            server.related, "for_artists", return_value=found
        ) as lookup:
            with self.get("/api/insights/related?period=30d") as response:
                payload = json.load(response)
                self.assertEqual(payload["seeds"], ["Diego 900", "Nsqk", "ABHIR"])
                self.assertEqual(payload["related"], found)
                self.assertTrue(payload["available"])
            lookup.assert_called_once_with(["Diego 900", "Nsqk", "ABHIR"])
            with self.assertRaises(HTTPError) as raised:
                self.get("/api/insights/related?period=decade")
            self.assertEqual(raised.exception.code, 400)
            raised.exception.close()

    def test_graph_endpoint(self):
        payload = {
            "period": "30d",
            "nodes": [{"id": "artist:a", "type": "artist", "label": "A"}],
            "edges": [],
        }
        with mock.patch.object(server.stats, "refresh", return_value=0), mock.patch.object(
            server.graph, "build", return_value=payload
        ) as build:
            with self.get("/api/graph?period=30d") as response:
                self.assertEqual(json.load(response)["nodes"][0]["id"], "artist:a")
            build.assert_called_once()
        with self.assertRaises(HTTPError) as raised:
            self.get("/api/graph?period=decade")
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_graph_related_endpoint_merges_extra_artists(self):
        overview = {"artists": [{"name": "Diego 900"}, {"name": "Nsqk"}]}
        nodes = {
            "nodes": [{"id": "artist:l'haine", "type": "artist", "label": "L'haine", "recommended": True}],
            "edges": [
                {"source": "artist:diego 900", "target": "artist:l'haine", "kind": "related", "weight": 1}
            ],
        }
        with mock.patch.object(server.stats, "refresh", return_value=0), mock.patch.object(
            server.insights, "overview", return_value=overview
        ), mock.patch.object(
            server.related, "for_artists", return_value=[{"name": "L'haine", "seed": "Diego 900"}]
        ) as lookup, mock.patch.object(
            server.graph, "related", return_value=nodes
        ):
            with self.get("/api/graph/related?period=30d") as response:
                payload = json.load(response)
        self.assertTrue(payload["available"])
        self.assertEqual(payload["nodes"][0]["label"], "L'haine")
        self.assertEqual(payload["seeds"], ["Diego 900", "Nsqk"])
        lookup.assert_called_once_with(["Diego 900", "Nsqk"])
        with self.assertRaises(HTTPError) as raised:
            self.get("/api/graph/related?period=decade")
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_video_endpoint(self):
        found = {
            "id": "AAAAAAAAAAA",
            "embed_url": "https://www.youtube-nocookie.com/embed/AAAAAAAAAAA?mute=1",
            "candidates": [],
        }
        with mock.patch.object(server.video, "lookup", return_value=found) as lookup:
            with self.get("/api/video?title=Song&artist=Artist") as response:
                payload = json.load(response)
        self.assertTrue(payload["available"])
        self.assertEqual(payload["video"]["id"], "AAAAAAAAAAA")
        lookup.assert_called_once_with("Artist", "Song")
        with self.assertRaises(HTTPError) as raised:
            self.get("/api/video?title=")
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_insights_endpoint_and_export(self):
        overview = {
            "contexts": [{"label": "Mi lista", "plays": 3, "ms": 600000, "image_url": None}],
            "context_total": 1,
            "sources": [],
            "completion": {"average": 0.9, "finished_ratio": 0.8},
            "artists": [],
        }
        recs = {
            "rediscover": [],
            "redesc" + "over_window_days": 3,
            "deep_cuts": [],
            "new_artists": [],
            "together": [],
        }
        with mock.patch.object(server.stats, "refresh", return_value=0), mock.patch.object(
            server.insights, "overview", return_value=overview
        ), mock.patch.object(server.insights, "recommendations", return_value=recs):
            with self.get("/api/insights?period=30d") as response:
                payload = json.load(response)
                self.assertEqual(payload["period"], "30d")
                self.assertEqual(payload["overview"]["context_total"], 1)
            with self.get("/api/insights?period=30d&format=html") as response:
                # The plain endpoint ignores unrelated query parameters.
                self.assertEqual(json.load(response)["period"], "30d")
            with self.get("/api/insights/export?period=30d&format=html") as response:
                self.assertEqual(response.headers.get_content_type(), "text/html")
                self.assertIn(
                    'attachment; filename="spotatui-descubrir-30d.html"',
                    response.headers.get("Content-Disposition", ""),
                )
                body = response.read()
                self.assertIn(b"Descubrir", body)
            with self.get("/api/insights/export?period=30d&format=json") as response:
                self.assertEqual(json.load(response)["period"], "30d")
            with self.assertRaises(HTTPError) as raised:
                self.get("/api/insights?period=decade")
            self.assertEqual(raised.exception.code, 400)
            raised.exception.close()
            with self.assertRaises(HTTPError) as raised:
                self.get("/api/insights/export?period=30d&format=pdf")
            self.assertEqual(raised.exception.code, 400)
            raised.exception.close()

    def state_payload(self):
        return {
            "bridge_version": 1,
            "track": {
                "uri": "spotify:track:test",
                "title": "The Nights",
                "artists": ["Avicii"],
                "album": "Stories",
                "duration_ms": 210000,
            },
            "is_playing": False,
            "progress_ms": 0,
            "lyrics": {"status": "not_started", "synced": False, "lines": []},
        }

    def test_transliterate_endpoint(self):
        with mock.patch.object(
            server.translate, "romanize_lines", return_value=["Kimi no namae"]
        ) as romanize:
            with self.post(
                "/api/transliterate", {"lines": ["君の名前"]}
            ) as response:
                body = json.load(response)
            self.assertTrue(body["available"])
            self.assertEqual(body["target"], "romaji")
            self.assertEqual(body["lines"], ["Kimi no namae"])
            romanize.assert_called_once_with(["君の名前"])
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/transliterate", {"lines": []})
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_player_commands_are_delivered_once_to_the_plugin(self):
        with self.post("/api/command", {"action": "play"}) as response:
            self.assertEqual(json.load(response)["queued"], 1)
        with self.post("/api/command", {"action": "seek", "position_ms": 12345}) as response:
            self.assertEqual(json.load(response)["queued"], 2)
        with self.post("/api/state", self.state_payload()) as response:
            commands = json.load(response)["commands"]
        self.assertEqual([item["action"] for item in commands], ["play", "seek"])
        self.assertEqual(commands[1]["position_ms"], 12345)
        with self.post("/api/state", self.state_payload()) as response:
            self.assertEqual(json.load(response)["commands"], [])

    def test_transfer_command_targets_a_device(self):
        with self.post(
            "/api/command",
            {"action": "transfer", "device_id": "dev-1", "device_name": "Cocina"},
        ) as response:
            self.assertTrue(json.load(response)["ok"])
        with self.post("/api/state", self.state_payload()) as response:
            commands = json.load(response)["commands"]
        self.assertEqual(commands[0]["action"], "transfer")
        self.assertEqual(commands[0]["device_id"], "dev-1")
        self.assertEqual(commands[0]["device_name"], "Cocina")
        for payload in (
            {"action": "transfer"},
            {"action": "transfer", "device_id": "bad id"},
        ):
            with self.assertRaises(HTTPError) as raised:
                self.post("/api/command", payload)
            self.assertEqual(raised.exception.code, 400)
            raised.exception.close()

    def test_shuffle_and_repeat_commands(self):
        with self.post("/api/command", {"action": "shuffle", "on": True}) as response:
            self.assertTrue(json.load(response)["ok"])
        with self.post("/api/command", {"action": "repeat", "mode": "track"}) as response:
            self.assertTrue(json.load(response)["ok"])
        with self.post("/api/state", self.state_payload()) as response:
            commands = json.load(response)["commands"]
        self.assertEqual(commands[0]["action"], "shuffle")
        self.assertTrue(commands[0]["on"])
        self.assertEqual(commands[1]["action"], "repeat")
        self.assertEqual(commands[1]["mode"], "track")
        for payload in (
            {"action": "shuffle", "on": "yes"},
            {"action": "shuffle"},
            {"action": "repeat", "mode": "all"},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(HTTPError) as raised:
                    self.post("/api/command", payload)
                self.assertEqual(raised.exception.code, 400)
                raised.exception.close()

    def test_player_commands_expire(self):
        with mock.patch.object(server.time, "time", return_value=1000):
            server.queue_command({"action": "play", "created_at_ms": 1_000_000})
        with mock.patch.object(server.time, "time", return_value=1021):
            self.assertEqual(server.drain_commands(), [])
        with mock.patch.object(server.time, "time", return_value=1000):
            server.queue_command({"action": "next", "created_at_ms": 1_000_000})
        with mock.patch.object(server.time, "time", return_value=1019):
            self.assertEqual([item["action"] for item in server.drain_commands()], ["next"])

    def test_player_commands_validate_their_payload(self):
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/command", {"action": "delete_everything"})
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/command", {"action": "seek", "position_ms": "later"})
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/command", {"action": "play_uri", "uri": "file:///etc/passwd"})
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()
        with self.post("/api/command", {"action": "volume", "percent": 999}) as response:
            self.assertTrue(json.load(response)["ok"])
        with self.post("/api/state", self.state_payload()) as response:
            commands = json.load(response)["commands"]
        self.assertEqual(commands[0]["percent"], 100)

    def test_player_data_is_sanitized_and_attached_to_state(self):
        payload = {
            "queue": {
                "current": {
                    "uri": "spotify:track:one",
                    "title": "One",
                    "artists": ["Artist"],
                    "duration_ms": 1000,
                },
                "items": [
                    {"uri": "spotify:track:two", "title": "Two"},
                    {"title": ""},
                    "not a track",
                ],
            },
            "album": {
                "name": "The Album",
                "image_url": "https://img/cover.jpg",
                "tracks": [
                    {"uri": "spotify:track:one", "title": "One", "track_number": 1},
                    {"uri": "spotify:track:two", "title": "Two", "track_number": 2},
                ],
            },
            "devices": [
                {"id": "dev-1", "name": "Cocina", "kind": "speaker", "is_active": True, "volume_percent": 40},
                {"id": "dev-2", "name": "Portátil", "kind": "computer", "is_active": False},
                {"id": "", "name": "", "kind": "speaker", "is_active": False},
            ],
        }
        with self.post("/api/player", payload) as response:
            stored = json.load(response)
        self.assertEqual(stored["queue"], 1)
        self.assertEqual(stored["album_tracks"], 2)
        with self.get("/api/state") as response:
            player = json.load(response)["player"]
        self.assertEqual(player["album"]["name"], "The Album")
        self.assertEqual(len(player["album"]["tracks"]), 2)
        self.assertEqual(player["queue"]["current"]["title"], "One")
        self.assertEqual(len(player["queue"]["items"]), 1)
        self.assertEqual(
            [device["name"] for device in player["devices"]],
            ["Cocina", "Portátil"],
        )
        self.assertTrue(player["devices"][0]["is_active"])
        self.assertEqual(player["devices"][0]["volume_percent"], 40)
        with self.assertRaises(HTTPError) as raised:
            self.post("/api/player", ["not", "an", "object"])
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_analysis_without_preview_is_not_an_error(self):
        with mock.patch.object(server.analysis, "analyze_track", return_value=None):
            with self.get("/api/analysis?artist=A&title=B") as response:
                self.assertEqual(response.status, 200)
                self.assertFalse(json.load(response)["available"])

    def test_recap_and_achievements_endpoints(self):
        payload = {"period": "year", "total_ms": 0, "top_artists": []}
        with mock.patch.object(server.stats, "refresh", return_value=0), mock.patch.object(
            server.recap, "build", return_value=payload
        ), mock.patch.object(
            server.recap, "achievements", return_value=[{"id": "first_listen"}]
        ):
            with self.get("/api/recap?period=year") as response:
                self.assertEqual(json.load(response)["period"], "year")
            with self.get("/api/achievements") as response:
                self.assertEqual(len(json.load(response)["achievements"]), 1)

    def test_recap_rejects_an_unknown_period(self):
        with mock.patch.object(server.stats, "refresh", return_value=0), mock.patch.object(
            server.recap, "build", side_effect=ValueError("bad period")
        ):
            with self.assertRaises(HTTPError) as raised:
                self.get("/api/recap?period=decade")
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_cover_proxy_requires_a_url(self):
        with self.assertRaises(HTTPError) as raised:
            self.get("/api/cover")
        self.assertEqual(raised.exception.code, 400)
        raised.exception.close()

    def test_cover_proxy_refuses_local_and_non_http_targets(self):
        # The proxy exists so the page can read pixels; it must never be an
        # SSRF hole into the machine or the LAN.
        for target in (
            "file:///etc/passwd",
            "http://127.0.0.1:47621/api/state",
            "http://192.168.1.1/cover.png",
            "http://localhost:80/cover.png",
        ):
            with self.subTest(target=target):
                with self.assertRaises(HTTPError) as raised:
                    self.get("/api/cover?url=" + target)
                self.assertEqual(raised.exception.code, 404)
                raised.exception.close()


if __name__ == "__main__":
    unittest.main()
