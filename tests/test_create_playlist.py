import unittest

from fake_app import SCRIPTS, FakeApp, SharedChecks

GENERATE = "/api/generate"
STATUS = "/api/status/t-1"
RUNNING = (200, {"task": {"status": "running"}, "result": None})
LOST = (200, {"task": {"status": "not_found"}, "result": None})
DONE = (200, {"task": {"status": "completed"}, "result": {
    "playlist_name": "90s Grunge", "track_count": 24, "playlist_url": "https://open.spotify.com/playlist/x"}})


class CreatePlaylist(SharedChecks, FakeApp):
    script = "create_playlist.py"
    prefix = "KIPLAYLIST"
    service_variable = "KIPLAYLIST_SERVICE_URL"
    options = {"description": "90s grunge", "platform": "spotify"}

    def setUp(self):
        super().setUp()
        self.answers[GENERATE] = (202, {"success": True, "taskId": "t-1"})
        self.answers[STATUS] = [RUNNING, DONE]

    def command(self):
        """The script without the pause between two questions."""
        return ["-c", f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); import create_playlist as c; "
                      "c.POLL_EVERY = 0; c.run(c.main)"]

    def test_created(self):
        code, out, _ = self.run_script("--description", "90s grunge", "--platform", "spotify")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), ["✅ Created **90s Grunge** on Spotify: 24 tracks",
                                            "🎵 https://open.spotify.com/playlist/x"])
        # Name, number and an existing playlist are left to the app
        self.assertEqual(self.requests[1][3], {"platform": "spotify", "userPhrase": "90s grunge"})

    def test_all_options_and_the_words_of_the_user(self):
        text = "--platform $(id) `id` \"Beyoncé\"\nEOF"
        code, out, _ = self.as_json(description=text, playlist_name="It's $HOME", num_tracks=30, if_exists="append")
        self.assertEqual(code, 0)
        self.assertIn("Added to", out)
        self.assertEqual(self.requests[1][3], {"platform": "spotify", "userPhrase": text, "playlistName": "It's $HOME",
                                               "numTracks": 30, "conflictAction": "append"})

    def test_wrong_options(self):
        for wrong in ({"platform": "napster"}, {"num_tracks": 4}, {"num_tracks": 101}, {"description": " "},
                      {"if_exists": "replace"}):
            self.assertEqual(self.as_json(**wrong)[0], 2, wrong)
        self.assertEqual(self.requests, [])

    def test_errors_at_the_start(self):
        for status, body, text in (
            (400, {"error": "Please connect your Tidal account in Settings first."}, "connect your Tidal account"),
            (402, {"error": "Insufficient tokens", "message": "You have run out of AI tokens."}, "run out of AI tokens"),
            (403, {"error": "Access denied"}, "no active plan"),
            (409, {"conflict": True, "message": "A playlist with this name already exists"}, "--if-exists append"),
            (500, {"error": "The playlist could not be started"}, "could not be started"),
            (504, b"", "It may still be created"),
        ):
            self.answers[GENERATE] = (status, body)
            code, out, err = self.as_json()
            self.assertEqual((code, out), (1, ""))
            self.assertIn(text, err)
            self.assertNotIn(STATUS, self.paths())

    def test_failed_later(self):
        self.answers[STATUS] = (200, {"task": {"status": "failed", "error": "No matching tracks found on Spotify."}})
        code, _, err = self.as_json()
        self.assertEqual(code, 1)
        self.assertIn("No matching tracks found", err)

    def test_one_failed_answer_does_not_end_the_wait(self):
        self.answers[STATUS] = [(502, b""), LOST, RUNNING, (502, b""), LOST, DONE]
        self.assertEqual(self.as_json()[0], 0)

    def test_lost_task(self):
        self.answers[STATUS] = LOST
        code, _, err = self.as_json()
        self.assertEqual(code, 1)
        self.assertIn("check your playlists", err)
        self.assertEqual(self.paths().count(STATUS), 3)


if __name__ == "__main__":
    unittest.main()
