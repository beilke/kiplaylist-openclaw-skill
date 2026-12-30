"""Talks to the app: settings, sign-in, requests and clear errors.

The same file is in travelagent-openclaw-skill and kiplaylist-openclaw-skill:
change it in both. Only the standard library is needed.
"""

from __future__ import annotations

import http.client
import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

ACCOUNTS_URL = "https://auth.beilke.com.br"
KEY_HELP = (
    f"Open {ACCOUNTS_URL}/account?tab=connections → OpenClaw, switch it on or click 'Create new key', and copy the key.\n"
    "The same key works for KiPlaylist and Travel Agent; a new key replaces the old one in both."
)


class AppError(Exception):
    """Something the user should read; the message never contains the key."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status  # HTTP status, or None when the app did not answer


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the key or the sign-in to another address."""

    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def base_url(variable: str, default: str) -> str:
    """The address of a service: https only, except on this computer."""
    url = (os.getenv(variable) or default).strip().rstrip("/")
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        host = None
    local = host in ("localhost", "127.0.0.1", "::1")
    if not host or parts.username or not (parts.scheme == "https" or (parts.scheme == "http" and local)):
        raise AppError(f"{variable} must be an address that starts with https://")
    return url


def call(url: str, payload: dict | None = None, token: str | None = None, timeout: int = 30) -> dict:
    """POST the payload, or GET without one. Returns the JSON object of the answer."""
    # Without a name of its own the request is refused before it reaches the app
    headers = {"Accept": "application/json", "User-Agent": "beilke-openclaw-skill"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    host = urlsplit(url).hostname
    try:
        with _opener.open(urllib.request.Request(url, data=body, headers=headers), timeout=timeout) as response:
            answer = json.loads(response.read())
    except urllib.error.HTTPError as error:
        with error:
            raise AppError(_reason(error, host), error.code) from None
    except ValueError:
        raise AppError(f"{host} sent an answer that is not JSON.") from None
    except TimeoutError:
        raise AppError(f"{host} did not answer within {timeout} seconds.") from None
    except (OSError, http.client.HTTPException) as error:
        raise AppError(f"Could not reach {host}: {getattr(error, 'reason', error)}") from None
    if not isinstance(answer, dict):
        raise AppError(f"{host} sent an unexpected answer.")
    return answer


def _reason(error: urllib.error.HTTPError, host: str) -> str:
    """What the app says about a refused request, else a text for the status."""
    if 300 <= error.code < 400:
        return f"{host} sent a redirect, which is not followed to protect your key. Check the address."
    if error.code == 429:
        return "Too many requests. Please wait some minutes and try again."
    try:
        answer = json.loads(error.read())
        said = answer.get("message") or answer.get("error") or answer.get("detail")
    except (OSError, ValueError, AttributeError):
        said = None
    if isinstance(said, str) and said.strip():
        return one_line(said)
    if error.code >= 500:
        return f"{host} has a problem (HTTP {error.code}). Please try again later."
    return f"{host} refused the request (HTTP {error.code})."


def one_line(text: object, limit: int = 300) -> str:
    return " ".join(str(text).split())[:limit]


def sign_in(key_variable: str, auth_variable: str) -> str:
    """Exchange the personal key for a sign-in that is valid for one hour."""
    key = (os.getenv(key_variable) or "").strip()
    if not key:
        raise AppError(f"{key_variable} is not set.\n{KEY_HELP}\nThen follow 'Setup' in SKILL.md.")
    url = base_url(auth_variable, ACCOUNTS_URL)
    try:
        token = call(f"{url}/api/openclaw/skill/authenticate", {"openclaw_api_key": key}).get("token")
    except AppError as error:
        if error.status == 401:
            raise AppError(f"The key in {key_variable} is wrong or no longer valid.\n{KEY_HELP}", 401) from None
        raise
    if not token:
        raise AppError("The sign-in did not work: no token in the answer.")
    return token


def read_args(parser):
    """The options of the command line, or with --json a JSON object from stdin.

    From stdin the user's words never pass through the shell.
    """
    if sys.argv[1:] != ["--json"]:
        return parser.parse_args()
    try:
        given = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if not isinstance(given, dict):
            raise ValueError
    except ValueError:
        parser.error("--json needs one JSON object on stdin")
    return parser.parse_args([f"--{name.replace('_', '-')}={value}" for name, value in given.items()
                              if value is not None])


def run(main) -> None:
    """Run the script: answers go to stdout, problems to stderr with exit code 1."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except AppError as error:
        print(f"❌ {error}", file=sys.stderr)
        sys.exit(1)
