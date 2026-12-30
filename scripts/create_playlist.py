#!/usr/bin/env python3
"""Create a playlist with KiPlaylist. See SKILL.md for setup and use."""

from __future__ import annotations

import argparse
import time
from urllib.parse import quote

from app_client import AppError, base_url, call, one_line, read_args, run, sign_in

PLATFORMS = {
    "spotify": "Spotify",
    "plex": "Plex",
    "jellyfin": "Jellyfin",
    "tidal": "Tidal",
    "deezer": "Deezer",
    "youtube_music": "YouTube Music",
    "youtube_video": "YouTube",
}
START_WAIT = 90  # seconds
MAX_WAIT = 300
POLL_EVERY = 5
MAX_MISSES = 3  # answers in a row without a usable state
CHECK_FIRST = "It may still be created: check your playlists before you start it again."


def start(url: str, token: str, args: argparse.Namespace) -> str:
    """Start the playlist; returns the id of the task."""
    payload = {"platform": args.platform, "userPhrase": args.description}
    # Left out, the app uses the user's own default
    if args.num_tracks:
        payload["numTracks"] = args.num_tracks
    if args.playlist_name:
        payload["playlistName"] = args.playlist_name
    if args.if_exists:
        payload["conflictAction"] = args.if_exists
    try:
        task_id = call(f"{url}/api/generate", payload, token, timeout=START_WAIT).get("taskId")
    except AppError as error:
        if error.status == 409:
            raise AppError("Nothing was created: a playlist with this name already exists. Ask the user for another "
                           "name, or whether to add the songs to it (--if-exists append) or to delete it and "
                           "create it again (--if-exists overwrite).", 409) from None
        if error.status == 403:
            raise AppError("Your account has no access to KiPlaylist, or no active plan or trial.", 403) from None
        if error.status is None or error.status > 500:  # no answer of the app: it may have started all the same
            raise AppError(f"{error}\n{CHECK_FIRST}") from None
        raise
    if not task_id:
        raise AppError("KiPlaylist did not start the playlist.")
    return task_id


def wait(url: str, token: str, task_id: str) -> dict:
    """Ask until the playlist is done; one failed answer does not end the wait."""
    misses = 0
    end = time.monotonic() + MAX_WAIT
    while time.monotonic() < end:
        time.sleep(POLL_EVERY)
        try:
            data = call(f"{url}/api/status/{quote(str(task_id), safe='')}", token=token)
        except AppError:
            data = {}
        task = data.get("task") or {}
        status = task.get("status")
        if status == "failed":
            raise AppError(f"The playlist was not created: {one_line(task.get('error') or 'unknown reason')}")
        if status == "completed" and data.get("result"):
            return data["result"]
        misses = 0 if status in ("pending", "running") else misses + 1
        if misses >= MAX_MISSES:
            raise AppError(f"KiPlaylist does not say how the playlist is going. {CHECK_FIRST}")
    raise AppError(f"The playlist was not ready after {MAX_WAIT // 60} minutes. {CHECK_FIRST}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a playlist with KiPlaylist", allow_abbrev=False,
                                     epilog="--json alone reads these options as a JSON object from stdin.")
    parser.add_argument("--description", required=True, help="the playlist in the user's words")
    parser.add_argument("--platform", required=True, choices=PLATFORMS)
    parser.add_argument("--playlist-name", metavar="TEXT", help="default: the name in the user's KiPlaylist settings")
    parser.add_argument("--num-tracks", type=int, metavar="N",
                        help="5 to 100; default: the number in the user's KiPlaylist settings")
    parser.add_argument("--if-exists", choices=("append", "overwrite"),
                        help="when a playlist has this name: add the songs, or delete it and create it again; "
                             "default: create nothing and say so")
    args = read_args(parser)
    args.description = args.description.strip()
    args.playlist_name = (args.playlist_name or "").strip()
    if not args.description:
        parser.error("the description is empty")
    if args.num_tracks is not None and not 5 <= args.num_tracks <= 100:
        parser.error("--num-tracks must be 5 to 100")

    url = base_url("KIPLAYLIST_SERVICE_URL", "https://kiplaylist.com")
    token = sign_in("KIPLAYLIST_API_KEY", "KIPLAYLIST_AUTH_URL")
    result = wait(url, token, start(url, token, args))

    name = one_line(result.get("playlist_name") or args.playlist_name or "Playlist")
    done = "Added to" if args.if_exists == "append" else "Created"
    print(f"✅ {done} **{name}** on {PLATFORMS[args.platform]}: {result.get('track_count', '?')} tracks")
    link = str(result.get("playlist_url") or result.get("playlist_web_url") or "")
    if link.startswith(("https://", "http://")):
        print(f"🎵 {one_line(link, 1000)}")


if __name__ == "__main__":
    run(main)
