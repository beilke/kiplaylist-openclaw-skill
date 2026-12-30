"""A fake app on this computer, so that the tests need no network and no key.

The same file is in travelagent-openclaw-skill and kiplaylist-openclaw-skill.
"""

import json
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
KEY = "test-key-0123"
SIGN_IN = "/api/openclaw/skill/authenticate"


class FakeApp(unittest.TestCase):
    script = ""  # file in scripts/
    prefix = ""  # of the environment variables
    service_variable = ""

    def setUp(self):
        test = self
        self.requests = []  # (method, path, headers, body)
        # path -> (status, body) or a list of them, one for each request
        self.answers = {SIGN_IN: (200, {"success": True, "token": "short-token"})}

        class Handler(BaseHTTPRequestHandler):
            def answer(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                test.requests.append((self.command, self.path, self.headers, json.loads(body) if body else None))
                answer = test.answers.get(self.path, (404, {"error": "Not found"}))
                if isinstance(answer, list):
                    answer = answer.pop(0) if len(answer) > 1 else answer[0]
                status, content = answer
                self.send_response(status)
                if 300 <= status < 400:
                    self.send_header("Location", content)
                    content = {}
                self.end_headers()
                self.wfile.write(content if isinstance(content, bytes) else json.dumps(content).encode())

            do_GET = do_POST = answer

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def run_script(self, *args, stdin="", **env):
        """Run the script like OpenClaw does; the key must never be shown."""
        settings = {f"{self.prefix}_API_KEY": KEY, f"{self.prefix}_AUTH_URL": self.url, self.service_variable: self.url,
                    "NO_PROXY": "127.0.0.1", **env}
        done = subprocess.run([sys.executable, *self.command(), *args], input=stdin.encode(), capture_output=True,
                              env={**os.environ, **settings}, timeout=60)
        out, err = done.stdout.decode(), done.stderr.decode()
        self.assertNotIn(KEY, out + err)
        self.assertNotIn("Traceback", err)
        return done.returncode, out, err

    def command(self):
        return [str(SCRIPTS / self.script)]

    def paths(self):
        return [path for _, path, _, _ in self.requests]


class SharedChecks:
    """What both skills must do; `options` is a valid call as a dict."""

    options = {}

    def as_json(self, **more):
        return self.run_script("--json", stdin=json.dumps({**self.options, **more}))

    def test_missing_key(self):
        code, _, err = self.run_script("--json", stdin=json.dumps(self.options), **{f"{self.prefix}_API_KEY": ""})
        self.assertEqual(code, 1)
        self.assertIn(f"{self.prefix}_API_KEY is not set", err)
        self.assertEqual(self.requests, [])

    def test_only_https(self):
        for address in ("http://example.com", "ftp://example.com", "example.com", "https://user@example.com"):
            for variable in (f"{self.prefix}_AUTH_URL", self.service_variable):
                code, _, err = self.run_script("--json", stdin=json.dumps(self.options), **{variable: address})
                self.assertEqual(code, 1, address)
                self.assertIn(f"{variable} must be an address that starts with https://", err)

    def test_refused_key(self):
        self.answers[SIGN_IN] = (401, {"success": False, "message": "Invalid or unknown API key"})
        code, _, err = self.as_json()
        self.assertEqual(code, 1)
        self.assertIn("wrong or no longer valid", err)
        self.assertEqual(self.paths(), [SIGN_IN])

    def test_redirect_is_not_followed(self):
        for status in (301, 302, 307, 308):
            self.requests.clear()
            self.answers[SIGN_IN] = (status, f"{self.url}/elsewhere")
            code, _, err = self.as_json()
            self.assertEqual(code, 1)
            self.assertIn("redirect", err)
            self.assertEqual(self.paths(), [SIGN_IN])

    def test_key_goes_only_to_the_sign_in(self):
        self.as_json()
        for _, path, headers, body in self.requests:
            self.assertEqual(KEY in json.dumps([path, dict(headers), body]), path == SIGN_IN)
            self.assertNotIn(KEY, path)
            if path != SIGN_IN:
                self.assertEqual(headers["Authorization"], "Bearer short-token")
            # Python's own name is blocked in front of the apps
            self.assertNotIn("Python-urllib", headers["User-Agent"])

    def test_answer_that_is_not_json(self):
        self.answers[SIGN_IN] = (200, b"<html>")
        code, _, err = self.as_json()
        self.assertEqual(code, 1)
        self.assertIn("not JSON", err)

    def test_broken_input(self):
        for stdin in ("", "[]", "{", '{"unknown": 1}'):
            code, _, _ = self.run_script("--json", stdin=stdin)
            self.assertEqual(code, 2, stdin)
        self.assertEqual(self.requests, [])
