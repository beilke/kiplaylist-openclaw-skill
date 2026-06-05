---
name: "kiplaylist"
description: "Generate an AI-curated music playlist on Spotify, Plex, Tidal, YouTube Music, or Jellyfin using the user's kiplaylist.com account. Use when the user asks to create, generate, or build a playlist. Always invoke via the create_playlist script — never attempt playlist creation without it."
---

# KiPlaylist Skill

Generates AI-curated music playlists directly on the user's streaming platform accounts
(Spotify, Plex, Tidal, YouTube Music, Jellyfin) using the [kiplaylist.com](https://kiplaylist.com)
service.

## When to use

Use this skill whenever the user asks to:

- Create, generate, or build a playlist
- Make a playlist of a genre, decade, mood, artist, or activity (e.g. "workout", "focus")
- Add songs to a playlist on a specific platform

**Always** call `scripts/create_playlist.py` — never attempt to create playlists directly.

## Setup (required once)

1. Go to [kiplaylist.com](https://kiplaylist.com) → **Settings → Bot Configuration → OpenClaw**
2. Click **Generate Key** and copy the key shown (it is only displayed once)
3. In your OpenClaw settings, add the environment variable:
   ```
   KIPLAYLIST_API_KEY=<paste key here>
   ```
4. Reload OpenClaw — the skill is now active

## Supported platforms

| Platform       | Value to pass        |
|--------------- |----------------------|
| Spotify        | `spotify`            |
| Plex           | `plex`               |
| Tidal          | `tidal`              |
| YouTube Music  | `youtube_music`      |
| Jellyfin       | `jellyfin`           |

## CLI usage

```
python scripts/create_playlist.py \
  --description "TEXT" \
  --platform PLATFORM \
  [--num-tracks N]       # default: 25, range 5–50. Use 25 unless the user explicitly requests a different count.
  [--playlist-name TEXT] # optional custom name
```

**Track count rule:** Always use `--num-tracks 25` by default. Only pass a different value
if the user explicitly mentions a track count (e.g. "20 songs", "50 tracks").

## Environment variables

| Variable                | Required | Default                        | Description                          |
|-------------------------|----------|--------------------------------|--------------------------------------|
| `KIPLAYLIST_API_KEY`    | ✅ Yes   | —                              | Your personal key from kiplaylist.com |
| `KIPLAYLIST_AUTH_URL`   | No       | `https://auth.beilke.com.br`   | Auth service URL                     |
| `KIPLAYLIST_SERVICE_URL`| No       | `https://kiplaylist.com`       | Playlist generation service URL      |

## Output

The script prints one or two lines to stdout which OpenClaw shows to the user:

```
✅ Created **90s Grunge Essentials** on Spotify with 25 tracks!
🎵 https://open.spotify.com/playlist/...
```

## Error messages

| Situation | Output |
|-----------|--------|
| `KIPLAYLIST_API_KEY` not set | Setup instructions printed, exit 1 |
| Invalid or expired key | Message directing user to regenerate the key, exit 1 |
| Monthly generation limit reached | Message suggesting upgrade on kiplaylist.com, exit 1 |
| Generation timeout (>120 s) | Timeout message, exit 1 |
