import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import clock_api  # noqa: E402


class FakeClock(BaseHTTPRequestHandler):
    requests = []
    responses = {}

    def _handle(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        url = urlparse(self.path)
        FakeClock.requests.append({"method": self.command, "path": url.path, "query": parse_qs(url.query),
                                   "headers": dict(self.headers), "body": body})
        code, text = FakeClock.responses.get(url.path, (200, '{"version":"0.2.1","screen":"weather"}'))
        data = text.encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = _handle

    def log_message(self, *args):
        pass


class ClockApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeClock)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.old_base = clock_api.BASE_URL
        clock_api.BASE_URL = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        clock_api.BASE_URL = cls.old_base

    def setUp(self):
        FakeClock.requests = []
        FakeClock.responses = {}

    def last(self):
        return FakeClock.requests[-1]

    def test_card_put_sends_multipart_file_with_ttl(self):
        clock_api.card_put(b"GIF89a-dados", 180)
        req = self.last()
        self.assertEqual(("POST", "/card"), (req["method"], req["path"]))
        self.assertEqual(["180"], req["query"]["ttl"])
        self.assertIn("multipart/form-data", req["headers"]["Content-Type"])
        self.assertIn(b'name="file"', req["body"])
        self.assertIn(b"GIF89a-dados", req["body"])

    def test_card_put_sends_urgent_flag(self):
        clock_api.card_put(b"GIF89a", 180, urgent=True)
        self.assertEqual(["1"], self.last()["query"]["urgent"])
        clock_api.card_put(b"GIF89a", 180)
        self.assertNotIn("urgent", self.last()["query"])

    def test_card_keep_and_clear(self):
        clock_api.card_keep(180)
        self.assertEqual(("/card/keep", ["180"]), (self.last()["path"], self.last()["query"]["ttl"]))
        clock_api.card_clear()
        self.assertEqual("/card/clear", self.last()["path"])

    def test_http_error_becomes_clock_error_with_code_and_message(self):
        FakeClock.responses["/card"] = (507, "sem espaço na flash")
        with self.assertRaises(clock_api.ClockError) as ctx:
            clock_api.card_put(b"GIF89a", 180)
        self.assertEqual(507, ctx.exception.code)
        self.assertIn("sem espaço", str(ctx.exception))

    def test_status_is_json(self):
        self.assertEqual("weather", clock_api.status()["screen"])

    def test_rotation_set_posts_json_body(self):
        items = [{"type": "weather", "seconds": 60}]
        clock_api.rotation_set(items)
        req = self.last()
        self.assertEqual(("POST", "/rotation"), (req["method"], req["path"]))
        self.assertEqual("application/json", req["headers"]["Content-Type"])
        self.assertEqual(items, json.loads(req["body"]))

    def test_gif_upload_uses_name_as_filename(self):
        clock_api.gif_upload("pokemon.gif", b"GIF89a")
        req = self.last()
        self.assertEqual("/gif/upload", req["path"])
        self.assertIn(b'filename="pokemon.gif"', req["body"])

    def test_settings_sends_query(self):
        clock_api.settings(brightness=40, city="Curitiba")
        self.assertEqual({"brightness": ["40"], "city": ["Curitiba"]}, self.last()["query"])

    def test_ota_uses_basic_auth_and_firmware_field(self):
        with tempfile.NamedTemporaryFile(suffix=".bin") as f:
            f.write(b"\xe9binario")
            f.flush()
            clock_api.ota(f.name, "relogio", "segredo")
        req = self.last()
        self.assertEqual(("POST", "/update"), (req["method"], req["path"]))
        self.assertTrue(req["headers"]["Authorization"].startswith("Basic "))
        self.assertIn(b'name="firmware"', req["body"])

    def test_www_upload_uses_auth_and_file_field(self):
        with tempfile.NamedTemporaryFile(suffix=".html") as f:
            f.write(b"<!doctype html>pagina")
            f.flush()
            clock_api.www_upload(f.name, "relogio", "segredo")
        req = self.last()
        self.assertEqual(("POST", "/www/upload"), (req["method"], req["path"]))
        self.assertTrue(req["headers"]["Authorization"].startswith("Basic "))
        self.assertIn(b'name="file"', req["body"])
        self.assertIn(b"<!doctype html>pagina", req["body"])

    def test_read_ota_credentials_from_secrets_header(self):
        with tempfile.NamedTemporaryFile("w", suffix=".h", delete=False) as f:
            f.write('#pragma once\n#define OTA_USER "relogio"\n#define OTA_PASS "a\\"b"\n')
        try:
            self.assertEqual(("relogio", 'a"b'), clock_api.ota_credentials(f.name))
        finally:
            os.unlink(f.name)


if __name__ == "__main__":
    unittest.main()
