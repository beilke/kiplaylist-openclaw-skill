# KiPlaylist — OpenClaw Skill

![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Platforms](https://img.shields.io/badge/platforms-Spotify%20%7C%20Plex%20%7C%20Tidal%20%7C%20YouTube%20Music%20%7C%20Jellyfin-purple)

Generate AI-curated music playlists directly from [OpenClaw](https://openclaw.ai) chat.  
Say *"Create a 90s rock playlist on Spotify"* and the playlist appears in your library in seconds — no web app needed.

---

## What It Does

The KiPlaylist skill connects OpenClaw to your [kiplaylist.com](https://kiplaylist.com) account. When you ask for a playlist, OpenClaw calls this skill, which:

1. Authenticates with kiplaylist.com using your personal API key
2. Submits the playlist request with your natural-language description
3. Polls until the playlist is created (usually 20–60 seconds)
4. Returns the playlist name, track count, and a direct link

**Supported platforms:** Spotify · Plex · Tidal · YouTube Music · Jellyfin

---

## Prerequisites

- An [OpenClaw](https://openclaw.ai) instance (self-hosted or cloud)
- A [kiplaylist.com](https://kiplaylist.com) account with at least one streaming platform connected

---

## Installation

```bash
# Navigate to your OpenClaw skills directory
cd "$CODEX_HOME/skills"

# Clone the skill (the folder must be named "kiplaylist")
git clone https://github.com/beilke/kiplaylist-openclaw-skill kiplaylist
```

Then set your API key in **OpenClaw → Settings → Environment:**

```
KIPLAYLIST_API_KEY=your-key-here
```

Reload OpenClaw — the skill activates automatically.

---

## Getting Your API Key

1. Log in to [kiplaylist.com](https://kiplaylist.com)
2. Go to **Settings → Bot Configuration → OpenClaw**
3. Click **Generate Key**
4. Copy the key — it is shown **only once**
5. Paste it into OpenClaw's environment settings as `KIPLAYLIST_API_KEY`

> If you lose the key, return to the same page and generate a new one (the old key is revoked automatically).

---

## Usage

Just describe the playlist you want in OpenClaw chat. Include the platform name:

```
Create a playlist of 90s grunge on Spotify
Make a workout playlist on Plex
Generate a jazz focus playlist on Tidal with 30 tracks
Build a best of Metallica playlist on Jellyfin
90s high-tempo gym bangers on YouTube Music
```

The skill auto-detects the platform and description — no special syntax required.

---

## Supported Platforms

| Platform       | Value expected by the script |
|----------------|------------------------------|
| Spotify        | `spotify`                    |
| Plex           | `plex`                       |
| Tidal          | `tidal`                      |
| YouTube Music  | `youtube_music`              |
| Jellyfin       | `jellyfin`                   |

---

## Environment Variables

| Variable                 | Required | Default                          | Description                                       |
|--------------------------|----------|----------------------------------|---------------------------------------------------|
| `KIPLAYLIST_API_KEY`     | ✅ Yes   | —                                | Your personal key from kiplaylist.com             |
| `KIPLAYLIST_AUTH_URL`    | No       | `https://auth.beilke.com.br`     | Override for self-hosted auth service             |
| `KIPLAYLIST_SERVICE_URL` | No       | `https://kiplaylist.com`         | Override for self-hosted playlist service         |

---

## How It Works

```
OpenClaw AI detects playlist request
       ↓
scripts/create_playlist.py is called
       ↓
POST /api/openclaw/skill/authenticate  →  short-lived JWT (1 h)
       ↓
POST /api/generate  {platform, description, numTracks}  →  taskId
       ↓
GET  /api/status/<taskId>  (poll every 5 s, max 120 s)
       ↓
✅ Created **Playlist Name** on Spotify with 25 tracks!
🎵 https://open.spotify.com/playlist/...
```

Your API key is exchanged for a short-lived token on every run. No credentials are stored inside OpenClaw.

No third-party Python packages are required — the script uses only the standard library (`urllib`). If `requests` is installed it is used automatically for better error messages.

---

## Troubleshooting

| Error message | Cause | Fix |
|---|---|---|
| `KIPLAYLIST_API_KEY is not set` | Environment variable missing | Add it in OpenClaw → Settings → Environment |
| `Authentication failed — your API key is invalid or has been revoked` | Key was regenerated or deleted | Generate a new key at kiplaylist.com → Settings → Bot Configuration → OpenClaw |
| `You've reached your monthly generation limit` | Subscription token quota used up | Upgrade at kiplaylist.com → Settings → Subscription |
| `Timed out waiting for playlist generation after 120 seconds` | Slow server response | Try again; the task may still be running |

---

## Updating

```bash
cd "$CODEX_HOME/skills/kiplaylist"
git pull
```

---

## License

MIT — see [LICENSE](LICENSE)
