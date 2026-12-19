import unittest
from unittest.mock import AsyncMock
import time
import main


class PresenceTests(unittest.TestCase):
    def setUp(self):
        self.track = main.Track.read({"playing": True, "title": "Song", "artist": "Artist",
            "position": 10, "duration": 120, "artwork": "https://i1.sndcdn.com/cover.jpg",
            "url": "https://soundcloud.com/artist/song", "artist_url": "https://soundcloud.com/artist"})

    def test_playing(self):
        data = self.track.options(2, True)
        self.assertEqual(data["details_url"], self.track.url)
        self.assertEqual(data["state_url"], self.track.artist_url)
        self.assertEqual(data["large_url"], self.track.url)
        self.assertEqual(data["small_url"], main.PROJECT_URL)
        self.assertEqual(data["small_text"], "SavageCloud")
        self.assertNotIn("large_text", data)

    def test_idle_and_pause(self):
        for item in [main.Idle(time.time()), main.Paused(self.track, time.time(), time.monotonic())]:
            for tooltip in [True, False]:
                data = item.options(2, tooltip)
                self.assertEqual(data["details_url"], main.PROJECT_URL)
                self.assertEqual(data["large_url"], main.PROJECT_URL)
                self.assertEqual("large_text" in data, tooltip)
                self.assertNotIn("small_image", data)

    def test_fallback_logo(self):
        t = main.Track.read({"playing": True, "title": "Song", "url": "https://soundcloud.com/artist/song"})
        self.assertEqual(t.options(2, True)["large_url"], main.PROJECT_URL)
        self.assertNotIn("large_text", t.options(2, False))

    def test_detection(self):
        self.assertEqual(main.classify_discord_path(r"C:\Users\user\AppData\Local\Discord\app-1.0\Discord.exe"), "classic")
        self.assertEqual(main.classify_discord_path(r"C:\Users\user\AppData\Local\Discord\phoenix-1.0\Discord.exe"), "phoenix")
        self.assertEqual(main.classify_discord_path(""), "unknown")

    def test_download_button(self):
        rpc = main.DirectRPC(main.CLIENT_ID)
        try:
            for item in (self.track, main.Idle(time.time()), main.Paused(self.track, time.time(), time.monotonic())):
                for level in (0, 1, 2, 3):
                    rpc.payload_level = level
                    activity = rpc.build_activity(item.options(2, False))
                    if level < 3:
                        self.assertEqual(activity["buttons"], [{"label": "Download SavageCloud", "url": main.PROJECT_URL + "/releases/latest"}])
                    else:
                        self.assertNotIn("buttons", activity)
        finally:
            rpc.close()

    def test_wire(self):
        rpc = main.DirectRPC(main.CLIENT_ID)
        try:
            for kind, seconds in [("classic", True), ("phoenix", False)]:
                rpc.client_kind = kind
                rpc.tooltip_override = "auto"
                data = self.track.options(2, rpc.large_logo_tooltip)
                payload = rpc.build_activity(data)
                self.assertEqual(payload["type"], 2)
                self.assertEqual(payload["assets"]["small_url"], main.PROJECT_URL)
                self.assertEqual(payload["timestamps"]["start"], data["start"] // (1000 if seconds else 1))
            rpc._activity = AsyncMock(side_effect=[main.RPCRejected(4000,"invalid"), main.RPCRejected(4000,"invalid"), None])
            rpc.update(**self.track.options(2, True))
            self.assertEqual(rpc.payload_level, 2)
            final_payload = rpc._activity.await_args.args[0]
            self.assertNotIn("details_url", final_payload)
            self.assertNotIn("small_url", final_payload["assets"])
            self.assertEqual(final_payload["type"], 2)
        finally:
            rpc.close()

if __name__ == "__main__":
    unittest.main()
