# KiPlaylist skill for OpenClaw

Create playlists from a chat with [OpenClaw](https://openclaw.ai), on Spotify, Plex, Jellyfin, Tidal, Deezer,
YouTube Music or YouTube, with [KiPlaylist](https://kiplaylist.com).

- "Create a playlist of 90s grunge on Spotify"
- "Make a workout playlist on Plex"
- "A jazz playlist for concentrating on Tidal with 30 songs"
- "Add some Metallica to my playlist Metal on Jellyfin"

[SKILL.md](SKILL.md) has the options, the rules for the assistant and the settings.

## Install

You need Python 3.9 or newer, no other packages, and an account at [KiPlaylist](https://kiplaylist.com) with a connected music service.

```sh
openclaw skills install git:beilke/kiplaylist-openclaw-skill
```

Or clone it into the skills folder of your OpenClaw; the folder must be named `kiplaylist`:

```sh
git clone https://github.com/beilke/kiplaylist-openclaw-skill kiplaylist
```

Then follow [Setup](SKILL.md#setup) and look at the result with `openclaw skills check`.
The settings in `openclaw.json` do not reach a sandboxed agent, see
[Skills config](https://docs.openclaw.ai/tools/skills-config).

## Update

- Installed with `openclaw`: run the install command again with `--force`. `openclaw skills update` does not
  cover skills from git.
- Cloned: `git pull` in the folder of the skill.

## How it works

1. `POST /api/openclaw/skill/authenticate` at Accounts: your key becomes a sign-in that is valid for one hour.
2. `POST /api/generate` at KiPlaylist starts the playlist.
3. `GET /api/status/<task>` every 5 seconds, for at most 5 minutes, until it is done.

The key is read from the environment and sent only to the sign-in address. The script uses https only and follows
no redirects, so the key and the sign-in cannot end up at another address.

## Problems

| Message | What to do |
| --- | --- |
| `..._API_KEY is not set` | Follow [Setup](SKILL.md#setup) |
| `The key in ... is wrong or no longer valid` | Create a new key and set it in both skills, KiPlaylist and Travel Agent |
| `You have run out of AI tokens` | Wait for the next billing cycle or change your plan |
| `a playlist with this name already exists` | Choose another name, `append` or `overwrite` |
| `It may still be created` | Look at your playlists before you start it again |

## Development

```sh
python3 -m unittest discover -s tests
```

The tests use a fake app on your computer: no network, no key. `scripts/app_client.py` and `tests/fake_app.py` are
the same in [travelagent-openclaw-skill](https://github.com/beilke/travelagent-openclaw-skill): change them in both.

## License

MIT, see [LICENSE](LICENSE)
