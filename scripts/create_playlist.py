#!/usr/bin/env python3
"""
KiPlaylist OpenClaw Skill — create_playlist.py
===============================================
Generates an AI-curated music playlist on the user's streaming platform
(Spotify, Plex, Tidal, YouTube Music, Jellyfin) via the kiplaylist.com service.

Usage:
    python create_playlist.py --description "TEXT" --platform PLATFORM
                              [--num-tracks N] [--playlist-name TEXT]

Environment variables:
    KIPLAYLIST_API_KEY      Your personal key from kiplaylist.com (required)
    KIPLAYLIST_AUTH_URL     Auth service base URL (default: https://auth.beilke.com.br)
    KIPLAYLIST_SERVICE_URL  Playlist service base URL (default: https://kiplaylist.com)

No third-party dependencies required — uses Python stdlib urllib.
If the 'requests' package is installed it is used instead (faster, better errors).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any

# ---------------------------------------------------------------------------
# Configuration from environment
# ---------------------------------------------------------------------------

AUTH_URL = os.getenv("KIPLAYLIST_AUTH_URL", "https://auth.beilke.com.br").rstrip("/")
SERVICE_URL = os.getenv("KIPLAYLIST_SERVICE_URL", "https://kiplaylist.com").rstrip("/")
API_KEY = os.getenv("KIPLAYLIST_API_KEY", "")

VALID_PLATFORMS = {"spotify", "plex", "tidal", "youtube_music", "jellyfin"}

# ---------------------------------------------------------------------------
# HTTP helpers (stdlib urllib — no pip required)
# ---------------------------------------------------------------------------

try:
    import requests as _requests  # type: ignore
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False


def _post(url: str, payload: dict, token: str | None = None) -> dict[str, Any]:
    """POST JSON payload, return parsed JSON response dict."""
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(payload).encode("utf-8")

    if _HAS_REQUESTS:
        resp = _requests.post(url, data=body, headers=headers, timeout=30)
        _check_status(resp.status_code, resp.text, url)
        return resp.json()

    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        _check_status(exc.code, body_text, url)
        raise  # unreachable after _check_status exits


def _get(url: str, token: str) -> dict[str, Any]:
    """GET with Authorization header, return parsed JSON response dict."""
    headers = {"Accept": "application/json", "Authorization": f"Bearer {token}"}

    if _HAS_REQUESTS:
        resp = _requests.get(url, headers=headers, timeout=30)
        _check_status(resp.status_code, resp.text, url)
        return resp.json()

    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        _check_status(exc.code, body_text, url)
        raise  # unreachable


def _check_status(status: int, body: str, url: str) -> None:
    """Handle specific HTTP error codes with friendly messages."""
    if status == 200 or status == 201:
        return  # success
    if status == 401:
        print(
            "❌ Authentication failed — your API key is invalid or has been revoked.\n"
            "   Generate a new key at kiplaylist.com → Settings → Bot Configuration → OpenClaw.",
            file=sys.stderr,
        )
        sys.exit(1)
    if status == 402:
        print(
            "⚠️ You've reached your monthly generation limit.\n"
            "   Visit kiplaylist.com → Settings → Subscription to upgrade your plan\n"
            "   or wait for your limit to reset next month.",
            file=sys.stderr,
        )
        sys.exit(1)
    if status == 400:
        print(f"❌ Bad request to {url}: {body}", file=sys.stderr)
        sys.exit(1)
    if status >= 500:
        print(
            f"❌ kiplaylist.com service error (HTTP {status}). Please try again later.",
            file=sys.stderr,
        )
        sys.exit(1)
    # Generic fallback
    print(f"❌ Unexpected HTTP {status} from {url}: {body}", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Business logic
# ---------------------------------------------------------------------------

def get_token(api_key: str) -> str:
    """Exchange the user API key for a short-lived JWT via the auth service."""
    url = f"{AUTH_URL}/api/openclaw/skill/authenticate"
    try:
        resp = _post(url, {"openclaw_api_key": api_key})
    except SystemExit:
        raise
    except Exception as exc:
        print(f"❌ Could not reach auth service ({AUTH_URL}): {exc}", file=sys.stderr)
        sys.exit(1)

    if not resp.get("success") or not resp.get("token"):
        msg = resp.get("message", "unknown error")
        print(
            f"❌ Authentication failed: {msg}\n"
            "   Generate or refresh your key at kiplaylist.com → Settings → Bot Configuration → OpenClaw.",
            file=sys.stderr,
        )
        sys.exit(1)

    return resp["token"]


def start_generation(
    token: str,
    platform: str,
    description: str,
    num_tracks: int = 25,
    playlist_name: str | None = None,
) -> str:
    """Submit playlist generation job. Returns task_id."""
    url = f"{SERVICE_URL}/api/generate"
    payload: dict[str, Any] = {
        "platform": platform,
        "userPhrase": description,
        "numTracks": num_tracks,
        "conflictAction": "replace",
    }
    if playlist_name:
        payload["playlistName"] = playlist_name

    try:
        resp = _post(url, payload, token=token)
    except SystemExit:
        raise
    except Exception as exc:
        print(f"❌ Could not reach kiplaylist service ({SERVICE_URL}): {exc}", file=sys.stderr)
        sys.exit(1)

    task_id = resp.get("taskId")
    if not task_id:
        print(f"❌ Could not start playlist generation. Response: {resp}", file=sys.stderr)
        sys.exit(1)

    return task_id


def poll_until_done(
    token: str,
    task_id: str,
    max_wait: int = 120,
    interval: int = 5,
) -> dict[str, Any]:
    """Poll /api/status/<task_id> until completed or failed."""
    url = f"{SERVICE_URL}/api/status/{task_id}"
    elapsed = 0

    while elapsed < max_wait:
        time.sleep(interval)
        elapsed += interval

        try:
            data = _get(url, token)
        except SystemExit:
            raise
        except Exception as exc:
            print(f"❌ Error polling status: {exc}", file=sys.stderr)
            sys.exit(1)

        task = data.get("task", {})
        status = task.get("status")

        if status == "completed":
            return data.get("result") or {}

        if status == "failed":
            error = task.get("error") or data.get("message") or "unknown error"
            print(f"❌ Playlist generation failed: {error}", file=sys.stderr)
            sys.exit(1)

        # Still processing — continue polling
        # (statuses: "pending", "processing", "queued", etc.)

    print(
        f"❌ Timed out waiting for playlist generation after {max_wait} seconds.\n"
        "   The task may still be running on kiplaylist.com — try again in a moment.",
        file=sys.stderr,
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    # Guard: ensure the API key is configured
    if not API_KEY:
        print(
            "❌ KIPLAYLIST_API_KEY is not set.\n\n"
            "To set up the KiPlaylist skill:\n"
            "  1. Go to kiplaylist.com → Settings → Bot Configuration → OpenClaw\n"
            "  2. Click 'Generate Key' and copy the key\n"
            "  3. Add KIPLAYLIST_API_KEY=<key> to your OpenClaw environment settings\n"
            "  4. Reload OpenClaw",
            file=sys.stderr,
        )
        sys.exit(1)

    parser = argparse.ArgumentParser(
        description="Generate an AI playlist on a streaming platform via kiplaylist.com"
    )
    parser.add_argument(
        "--description",
        required=True,
        help="Natural language description of the desired playlist",
    )
    parser.add_argument(
        "--platform",
        required=True,
        choices=sorted(VALID_PLATFORMS),
        help="Streaming platform to create the playlist on",
    )
    parser.add_argument(
        "--num-tracks",
        type=int,
        default=25,
        metavar="N",
        help="Number of tracks to include (5–50, default: 25)",
    )
    parser.add_argument(
        "--playlist-name",
        default=None,
        metavar="TEXT",
        help="Optional custom playlist name (AI generates one if omitted)",
    )
    args = parser.parse_args()

    # Clamp num_tracks to valid range
    num_tracks = max(5, min(50, args.num_tracks))

    # Step 1: authenticate
    token = get_token(API_KEY)

    # Step 2: submit generation job
    task_id = start_generation(
        token=token,
        platform=args.platform,
        description=args.description,
        num_tracks=num_tracks,
        playlist_name=args.playlist_name,
    )

    # Step 3: poll for completion
    result = poll_until_done(token, task_id)

    # Step 4: print result (OpenClaw captures stdout)
    name = (
        result.get("playlist_name")
        or args.playlist_name
        or "AI Generated Playlist"
    )
    count = result.get("track_count") or num_tracks
    url = result.get("playlist_url") or result.get("playlist_web_url") or ""

    platform_label = args.platform.replace("_", " ").title()
    print(f"✅ Created **{name}** on {platform_label} with {count} tracks!")
    if url:
        print(f"🎵 {url}")


if __name__ == "__main__":
    main()
