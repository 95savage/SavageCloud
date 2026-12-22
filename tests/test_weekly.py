from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import json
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

    def test_midnight_and_partial_install_week(self):
        # Install midweek: even a partial first calendar week counts.
        moment = datetime(2026, 12, 23, 14, 30)
        stats = main.WeeklyArtists(self.path, lambda: moment.date())
        stats.record("Radik")
        moment = datetime(2026, 12, 27, 23, 59, 59)
        stats.record("Radik")
        self.assertEqual(stats.champion(), (None, 0))
        moment = datetime(2026, 12, 28, 0, 0, 0)
        self.assertEqual(stats.champion(), ("radik", 1))
        stats.record("other")
        stats.record("other")
        stats.record("other")
        self.assertEqual(stats.champion(), ("radik", 1))
        moment = datetime(2027, 1, 4, 0, 0, 0)
        self.assertEqual(stats.champion(), ("other", 1))

    def test_consecutive_weeks_restart_and_new_winner(self):
        for day, expected in ((date(2026,12,21), 0), (date(2026,12,28), 1),
                              (date(2027,1,4), 2), (date(2027,1,11), 3)):
            self.day = day
            self.stats = main.WeeklyArtists(self.path, lambda: self.day)
            self.assertEqual(self.stats.streak_for("rAdIk"), expected)
            self.stats.record("RADIK")
            self.stats.record("radik")
            self.stats.record("Other")
            # Do not include the week in progress.
            self.assertEqual(self.stats.streak_for("Radik"), expected)
        self.assertEqual(self.stats.winners["2026-12-21"], "radik")
        self.day = date(2027,1,18)
        self.assertEqual(self.stats.champion(), ("radik", 4))
        for _ in range(3):
            self.stats.record("Other")
        self.day = date(2027,1,25)
        self.assertEqual(self.stats.champion(), ("other", 1))
        # A full week without plays breaks the streak.
        self.day = date(2027,2,1)
        self.assertEqual(self.stats.champion(), (None, 0))
        self.stats.record("Other")
        self.day = date(2027,2,8)
        self.assertEqual(self.stats.champion(), ("other", 1))

    def test_legacy_migration(self):
        self.path.write_text('{"2026-12-21":{"Radik":3,"radik":2},"2026-12-28":{"radik":4}}',
                             encoding="utf-8")
        self.day = date(2027,1,4)
        stats = main.WeeklyArtists(self.path, lambda: self.day)
        self.assertEqual(stats.champion(), ("radik", 2))
        stats.record("radik")
        loaded = main.WeeklyArtists(self.path, lambda: self.day)
        self.assertEqual(loaded.champion(), ("radik", 2))
        self.assertEqual(loaded.winners, {"2026-12-21":"radik"})
        self.day = date(2027,1,11)
        self.assertEqual(loaded.champion(), ("radik", 3))

    def test_collab_artist_parsing_and_deduplication(self):
        for name in ("niq , Radik", "niq & Radik", "niq x Radik",
                     "niq feat. Radik", "niq (feat. Radik)", "niq;Radik",
                     "niq + Radik", "niq × Radik", "niq ft Radik"):
            self.assertEqual(main.artist_keys(name), ("niq", "radik"))
        self.assertEqual(main.artist_keys("Xavier, Radik, RADIK, Niq"), ("xavier", "radik", "niq"))
        self.assertEqual(main.artist_keys("AC/DC"), ("ac/dc",))
        self.assertEqual(main.artist_keys(""), ())
        self.stats.record("niq, Radik, radik")
        self.stats.record("Radik")
        self.assertEqual(self.stats.weeks["2026-12-21"], {"niq":1,"radik":2})
        self.day = date(2026,12,28)
        self.assertEqual(self.stats.streak_for("niq, RADIK"), 1)
        self.assertEqual(self.stats.streak_for("niq"), 0)

    def test_collaboration_migration_v1_and_v2(self):
        counts = {"2026-12-21":{"niq , Radik":4,"radik":6,
                                "Radik, RADIK":2,"NIQ":1,"Other":3}}
        expected = {"niq":5,"radik":12,"other":3}
        for raw in (counts, {"version":2,"weeks":counts,"winners":{"2026-12-14":"radik"}}):
            with self.subTest(raw=raw):
                self.path.write_text(json.dumps(raw), encoding="utf-8")
                self.day = date(2026,12,28)
                loaded = main.WeeklyArtists(self.path, lambda: self.day)
                self.assertEqual(loaded.weeks["2026-12-21"], expected)
                self.assertEqual(loaded.winner(), "radik")
                self.assertEqual(loaded.winners, raw.get("winners", {}))
                saved = json.loads(self.path.read_text(encoding="utf-8"))
                self.assertEqual(saved["version"], 3)
                self.assertEqual(saved["weeks"]["2026-12-21"], expected)
                # The migration must be idempotent across restart and new plays.
                loaded = main.WeeklyArtists(self.path, lambda: self.day)
                self.assertEqual(loaded.weeks["2026-12-21"], expected)
                loaded.record("Radik, niq")
                loaded = main.WeeklyArtists(self.path, lambda: self.day)
                self.assertEqual(loaded.weeks["2026-12-21"], expected)
                self.assertEqual(loaded.weeks["2026-12-28"], {"radik":1,"niq":1})

    def test_collaboration_playback_and_badge(self):
        self.stats.record("Radik")
        self.day = date(2026,12,28)
        store = main.MediaStore(self.stats)
        for pos in range(0, 44, 2):
            with patch.object(main.time, "monotonic", return_value=pos):
                store.update("tab", dict(playing=True, title="2016", artist="niq , Radik",
                    position=pos, duration=100, url="https://soundcloud.com/niq/2016"))
                track = store.active()
        self.assertEqual(self.stats.weeks["2026-12-28"], {"niq":1, "radik":1})
        self.assertEqual(track.weekly_top, 1)
        self.assertEqual(track.options(2)["state"], "niq , Radik • #1 last week")
        self.assertEqual(track.options(2)["state_url"], "https://soundcloud.com/niq")

    def test_streak_payload_and_limits(self):
        track = main.Track.read(dict(playing=True, title="Song", artist="radik",
            artwork="https://i1.sndcdn.com/cover.jpg", duration=100, position=50))
        top = replace(track, weekly_top=2, repeat_count=4)
        self.assertTrue(main.changed(replace(top, weekly_top=1), top))
        rpc = main.DirectRPC(main.CLIENT_ID)
        try:
            rpc.client_kind = "phoenix"
            payload = rpc.build_activity(top.options(2, False))
            self.assertEqual(payload["state"], "radik • #1 for 2 weeks")
            self.assertEqual(payload["assets"]["large_text"], "×4 on repeat")
            rpc.client_kind = "classic"
            payload = rpc.build_activity(replace(top, artist="A"*128).options(2, True))
            self.assertLessEqual(len(payload["state"]), 128)
            self.assertTrue(payload["state"].endswith(" • #1 for 2 weeks · ×4 on repeat"))
        finally:
            rpc.close()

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
