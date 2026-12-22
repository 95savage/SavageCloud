from dataclasses import replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import main


class WeeklyTests(unittest.TestCase):
    def setUp(self):
        self.day = date(2026, 12, 21)
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "weekly_artists.json"
        self.stats = main.WeeklyArtists(self.path, lambda: self.day)

    def test_previous_week_and_case(self):
        for artist in ("Radik", "radik", "RADIK", "Other", "Other"):
            self.stats.record(artist)
        self.assertIsNone(self.stats.winner())
        self.day = date(2026, 12, 27)
        self.assertFalse(self.stats.is_top("Radik"))
        self.day = date(2026, 12, 28)
        self.assertTrue(self.stats.is_top("Radik"))
        self.assertTrue(self.stats.is_top("radik"))
        self.assertFalse(self.stats.is_top("Other"))
        for _ in range(5):
            self.stats.record("Other")
        self.assertEqual(self.stats.winner(), "radik")
        self.day = date(2027, 1, 4)
        self.assertEqual(self.stats.winner(), "other")
        self.day = date(2027, 1, 11)
        self.assertIsNone(self.stats.winner())

    def test_persistence_and_tie(self):
        self.stats.record("Zulu")
        self.stats.record("Alpha")
        self.day = date(2026, 12, 28)
        loaded = main.WeeklyArtists(self.path, lambda: self.day)
        self.assertEqual(loaded.winner(), "alpha")
        self.assertEqual(loaded.weeks["2026-12-21"], {"alpha": 1, "zulu": 1})

    def test_play_count_and_badge(self):
        store = main.MediaStore(self.stats)
        clock = 0
        def tick(position, title="Song", artist="Radik", playing=True, elapsed=2):
            nonlocal clock
            clock += elapsed
            with patch.object(main.time, "monotonic", return_value=clock):
                store.update("tab", dict(playing=playing, title=title, artist=artist,
                    position=position, duration=100, url="https://soundcloud.com/artist/" + title))
                return store.active()
        for pos in range(0, 30, 2):
            tick(pos)
        self.assertEqual(self.stats.weeks, {})
        tick(30)
        self.assertEqual(self.stats.weeks["2026-12-21"], {"radik": 1})
        for _ in range(5):
            tick(30)
        tick(30, playing=False)
        tick(30, elapsed=4)
        for pos in range(32, 100, 2):
            tick(pos)
        tick(0)
        for pos in range(2, 32, 2):
            tick(pos)
        self.assertEqual(self.stats.weeks["2026-12-21"], {"radik": 2})
        # Another track by the same artist counts separately.
        tick(0, title="Other", artist="radik")
        tick(98, title="Other", artist="radik")
        tick(0, title="Other", artist="radik")
        self.assertEqual(self.stats.weeks["2026-12-21"], {"radik": 2})
        for pos in range(2, 32, 2):
            tick(pos, title="Other", artist="radik")
        self.assertEqual(self.stats.weeks["2026-12-21"], {"radik": 3})
        self.day = date(2026, 12, 28)
        result = tick(32, title="Other", artist="radik")
        self.assertTrue(result.weekly_top)
        self.assertEqual(result.options(2)["state"], "radik • #1 last week")
        self.assertNotIn("2026-12-28", self.stats.weeks)
        self.day = date(2027, 1, 4)
        self.assertFalse(tick(34, title="Other", artist="radik").weekly_top)

    def test_badge_and_repeat_payload(self):
        track = main.Track.read(dict(playing=True, title="Song", artist="Radik",
               artwork="https://i1.sndcdn.com/cover.jpg", duration=100, position=50,
               url="https://soundcloud.com/radik/song"))
        top = replace(track, weekly_top=True, repeat_count=3)
        self.assertTrue(main.changed(track, top))
        rpc = main.DirectRPC(main.CLIENT_ID)
        try:
            rpc.client_kind = "phoenix"
            payload = rpc.build_activity(top.options(2, False))
            self.assertEqual(payload["state"], "Radik • #1 last week")
            self.assertEqual(payload["assets"]["large_text"], "×3 on repeat")
            self.assertEqual(payload["state_url"], track.artist_url)
            rpc.client_kind = "classic"
            payload = rpc.build_activity(top.options(2, True))
            self.assertEqual(payload["state"], "Radik • #1 last week · ×3 on repeat")
            self.assertNotIn("large_text", payload["assets"])
            for item in (main.Idle(0), main.Paused(top, 0, 0)):
                self.assertNotIn("#1 last week", item.options(2)["state"])
        finally:
            rpc.close()


if __name__ == "__main__":
    unittest.main()
