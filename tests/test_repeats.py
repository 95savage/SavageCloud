from dataclasses import replace
import time
import unittest
import main


class RepeatTests(unittest.TestCase):
    def setUp(self):
        self.sample = main.Track.read(dict(playing=True, title="Song", artist="Artist",
            url="https://soundcloud.com/artist/song", artwork="https://i1.sndcdn.com/cover.jpg", duration=100, position=0))
        self.streak = main.RepeatStreak()
        self.clock = 0

    def tick(self, pos, song=None, elapsed=2):
        self.clock += elapsed
        return self.streak.observe(replace(song or self.sample, position=pos, received=self.clock))

    def lap(self):
        for pos in range(0, 100, 2):
            self.tick(pos)
        return self.tick(0)

    def test_consecutive_laps(self):
        self.assertEqual(self.lap().repeat_count, 2)
        self.assertEqual(self.lap().repeat_count, 3)
        self.assertEqual(self.tick(0).repeat_count, 3)
        self.assertEqual(self.lap().repeat_count, 4)

    def test_seek_does_not_count(self):
        self.tick(0)
        self.tick(98)
        self.assertEqual(self.tick(0).repeat_count, 1)
        self.tick(10, elapsed=10)
        self.assertEqual(self.tick(0).repeat_count, 1)

    def test_pause_and_resume(self):
        for pos in range(0, 60, 2):
            self.tick(pos)
        self.streak.paused = True
        self.tick(58, elapsed=100)
        for pos in range(60, 100, 2):
            self.tick(pos)
        self.assertEqual(self.tick(0).repeat_count, 2)

    def test_new_song_resets(self):
        self.lap()
        self.lap()
        diff = replace(self.sample, url="https://soundcloud.com/artist/other")
        self.assertEqual(self.tick(0, song=diff).repeat_count, 1)
        self.assertEqual(self.tick(0).repeat_count, 1)

    def test_display_threshold_and_modes(self):
        rpc = main.DirectRPC(main.CLIENT_ID)
        try:
            for n in (1, 2, 3, 4):
                track = replace(self.sample, repeat_count=n)
                rpc.client_kind = "phoenix"
                payload = rpc.build_activity(track.options(2, False))
                self.assertEqual(payload["state"], "Artist")
                if n < 3:
                    self.assertNotIn("large_text", payload["assets"])
                else:
                    self.assertEqual(payload["assets"]["large_text"], f"×{n} on repeat")
                rpc.client_kind = "classic"
                payload = rpc.build_activity(track.options(2, True))
                self.assertEqual(payload["state"], "Artist" if n < 3 else f"Artist · ×{n} on repeat")
                self.assertNotIn("large_text", payload["assets"])
            for idle in (main.Idle(time.time()), main.Paused(track,time.time(),0)):
                self.assertNotIn("repeat_text", idle.options(2,False))
        finally:
            rpc.close()

    def test_repeat_changes_identity(self):
        self.assertTrue(main.changed(replace(self.sample, repeat_count=2),
                                     replace(self.sample, repeat_count=3)))

if __name__ == "__main__":
    unittest.main()
