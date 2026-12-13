import unittest
import os
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import httpx
import psycopg

from tracker import parse, settings, poll, save


class TrackerTest(unittest.TestCase):
    def test_settings(self):
        sid = "76561198000000000"
        self.assertEqual(settings(dict(STEAM_IDS=f"{sid}, {sid}", STEAM_API_KEY="x")),
                         ([sid], "x", 60))
        for env in ({}, dict(DEMO="true", POLL_SECONDS="0"),
                    dict(STEAM_IDS="abc", STEAM_API_KEY="x")):
            with self.assertRaises(ValueError):
                settings(env)

    def test_player(self):
        self.assertIsNone(parse({}))
        self.assertIsNone(parse(dict(personastate=-1)))
        self.assertEqual(parse(dict(steamid="1", personastate=1, gameid="10")),
                         ("1", "1", "Online", "10", "App 10"))

    def test_batches_and_missing_profiles(self):
        ids = [str(i) for i in range(101)]
        db = Mock()
        calls = []

        def respond(request):
            batch = request.url.params["steamids"].split(",")
            calls.append(len(batch))
            if len(batch) == 100:
                return httpx.Response(429)
            return httpx.Response(200, json={"response": {"players": []}})

        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            from contextlib import nullcontext
            db.transaction.return_value = nullcontext()
            with self.assertLogs(level="WARNING") as logs:
                poll(db, client, ids, "secret", timedelta(minutes=1))
            self.assertNotIn("secret", str(logs.output))
        self.assertEqual(calls, [100, 1])
        db.execute.assert_not_called()

    @unittest.skipUnless(os.getenv("PGHOST"), "PostgreSQL erforderlich")
    def test_intervals(self):
        start = datetime(2025, 1, 1, tzinfo=timezone.utc)
        step = timedelta(minutes=1)
        with psycopg.connect() as db:
            db.execute("CREATE TEMP TABLE activity (LIKE public.activity INCLUDING ALL)")
            for minute, status, game in [
                (0, "Online", None), (1, "Online", None),
                (2, "Online", "Portal"), (3, "Online", "Hades"),
                (5, "Online", "Hades"), (6, "Offline", None)
            ]:
                save(db, ("1", "Test", status, None, game), start + step * minute, step)
            rows = db.execute("""
                SELECT game, extract(epoch FROM ends_at-started_at)
                FROM activity ORDER BY started_at
            """).fetchall()
            self.assertEqual(rows, [(None, 120), ("Portal", 60), ("Hades", 60),
                                    ("Hades", 60), (None, 60)])


if __name__ == "__main__":
    unittest.main()
