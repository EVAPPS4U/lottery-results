import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from feed import build
from feed.build import FeedError
from feed.games import GAMES

GAME = {g.id: g for g in GAMES}
TODAY = date(2026, 12, 5)


def pb(d, nums="01 28 34 39 44 16", mult="4", dp=None):
    row = {"draw_date": f"{d}T00:00:00.000", "winning_numbers": nums, "multiplier": mult}
    if dp:
        row["double_play_winning_numbers"] = dp
    return row


def mm(d, nums="10 17 23 33 49", ball="13", mult=None):
    row = {"draw_date": f"{d}T00:00:00.000", "winning_numbers": nums, "mega_ball": ball}
    if mult:
        row["multiplier"] = mult
    return row


def mfl(d, nums="01 20 25 45 46", ball="3"):
    return {"draw_date": f"{d}T00:00:00.000", "winning_numbers": nums, "mill_ball": ball}


SAMPLE = {
    "powerball": [pb("2026-11-30", "01 04 32 51 68 23", "2"), pb("2026-12-02", dp="05 08 17 24 66 12")],
    "mega_millions": [mm("2026-12-01", "11 26 29 31 52", "10"), mm("2026-12-04")],
    "millionaire_for_life": [mfl("2026-12-03", "06 11 20 21 28", "5"), mfl("2026-12-04")],
}


class ParseTests(unittest.TestCase):
    def test_powerball_splits_last_number_as_bonus(self):
        d = build.parse_draw(GAME["powerball"], pb("2026-12-02", "44 01 28 34 39 16"))
        self.assertEqual(d, {"date": "2026-12-02", "numbers": [1, 28, 34, 39, 44], "bonus": 16, "multiplier": 4})

    def test_double_play_kept_and_validated(self):
        d = build.parse_draw(GAME["powerball"], pb("2026-12-02", dp="05 08 17 24 66 12"))
        self.assertEqual(d["double_play"], {"numbers": [5, 8, 17, 24, 66], "bonus": 12})
        with self.assertRaises(FeedError):
            build.parse_draw(GAME["powerball"], pb("2026-12-02", dp="05 08 17 24 70 12"))

    def test_mega_ball_range_follows_the_2025_redesign(self):
        build.parse_draw(GAME["mega_millions"], mm("2025-04-04", ball="25"))  # old matrix
        with self.assertRaises(FeedError):
            build.parse_draw(GAME["mega_millions"], mm("2025-04-08", ball="25"))

    def test_rejects_bad_draws(self):
        bad = [
            (GAME["powerball"], pb("2026-12-01")),                       # Tuesday
            (GAME["powerball"], pb("2026-12-02", "01 28 34 39 70 16")),  # white > 69
            (GAME["powerball"], pb("2026-12-02", "01 28 34 39 44 27")),  # PB > 26
            (GAME["powerball"], pb("2026-12-02", "01 01 34 39 44 16")),  # duplicate
            (GAME["powerball"], pb("2026-12-02", "01 28 34 39 16")),     # too few
            (GAME["millionaire_for_life"], mfl("2026-12-04", ball="6")),
            (GAME["millionaire_for_life"], mfl("2026-02-21")),           # before launch
            (GAME["mega_millions"], {"draw_date": "2026-12-04T00:00:00.000", "winning_numbers": "10 17 23 33 49"}),
        ]
        for game, row in bad:
            with self.subTest(row=row), self.assertRaises(FeedError):
                build.parse_draw(game, row)

    def test_rejects_future_and_duplicate_dates(self):
        with self.assertRaises(FeedError):
            build.build_game(GAME["millionaire_for_life"], [mfl("2026-12-06")], TODAY)
        with self.assertRaises(FeedError):
            build.build_game(GAME["millionaire_for_life"], [mfl("2026-12-04"), mfl("2026-12-04")], TODAY)


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.data = {k: list(v) for k, v in SAMPLE.items()}

    def tearDown(self):
        self.tmp.cleanup()

    def run_feed(self, **kw):
        return build.run(fetch=lambda g: self.data[g.id], out=self.out, today=TODAY, **kw)

    def test_writes_files_and_is_idempotent(self):
        self.assertEqual(set(self.run_feed()), {"powerball.json", "mega_millions.json",
                                                "millionaire_for_life.json", "latest.json"})
        latest = json.loads((self.out / "latest.json").read_text(encoding="utf-8"))
        self.assertEqual(latest["schema"], 1)
        self.assertEqual(latest["newest_draw"], "2026-12-04")
        self.assertEqual(latest["games"]["mega_millions"]["draws"][0]["date"], "2026-12-04")  # newest first
        self.assertEqual(self.run_feed(), [])  # nothing changed, nothing written

    def test_new_draw_is_appended(self):
        self.run_feed()
        self.data["millionaire_for_life"].append(mfl("2026-12-05", "02 03 04 05 06", "1"))
        self.assertIn("millionaire_for_life.json", self.run_feed())

    def test_source_changing_a_published_draw_fails_and_writes_nothing(self):
        self.run_feed()
        before = (self.out / "latest.json").read_text(encoding="utf-8")
        self.data["mega_millions"][1] = mm("2026-12-04", ball="14")
        with self.assertRaises(FeedError):
            self.run_feed()
        self.assertEqual((self.out / "latest.json").read_text(encoding="utf-8"), before)

    def test_source_dropping_a_published_draw_fails(self):
        self.run_feed()
        self.data["powerball"].pop(0)
        with self.assertRaises(FeedError):
            self.run_feed()

    def test_check_only_writes_nothing(self):
        self.run_feed(check_only=True)
        self.assertEqual(list(self.out.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
