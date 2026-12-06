"""Game definitions: where each game's results come from and what a valid draw looks like.

Ranges can change when a game is redesigned, so each game lists its matrix "eras".
A draw is validated against the era in force on its draw date.
"""
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Era:
    start: date          # first draw date this matrix applies to
    white_max: int       # white balls are 1..white_max
    bonus_max: int       # bonus ball is 1..bonus_max


@dataclass(frozen=True)
class Game:
    id: str              # matches LotteryGame.id in the app
    name: str
    dataset: str         # NY Open Data (data.ny.gov) Socrata dataset id
    bonus_field: str | None   # field holding the bonus ball, or None if it's the 6th number
    draw_weekdays: frozenset[int]  # date.weekday(): Mon=0 .. Sun=6
    first_draw: date
    eras: tuple[Era, ...]
    white_count: int = 5

    def era_for(self, d: date) -> Era:
        current = None
        for era in self.eras:
            if era.start <= d:
                current = era
        if current is None:
            raise ValueError(f"{self.id}: no matrix for {d}")
        return current


# History published from this date. Older draws aren't needed to check tickets.
HISTORY_START = date(2025, 1, 1)

GAMES = (
    Game(
        id="powerball",
        name="Powerball",
        dataset="d6yy-54nr",
        bonus_field=None,  # "winning_numbers" is 5 white balls then the Powerball
        draw_weekdays=frozenset({0, 2, 5}),  # Mon, Wed, Sat
        first_draw=date(2015, 10, 7),
        eras=(Era(date(2015, 10, 7), 69, 26),),
    ),
    Game(
        id="mega_millions",
        name="Mega Millions",
        dataset="5xaw-6ayf",
        bonus_field="mega_ball",
        draw_weekdays=frozenset({1, 4}),  # Tue, Fri
        first_draw=date(2017, 10, 31),
        eras=(
            Era(date(2017, 10, 31), 70, 25),
            Era(date(2025, 4, 8), 70, 24),  # April 2025 redesign
        ),
    ),
    Game(
        id="millionaire_for_life",
        name="Millionaire for Life",
        dataset="a4w9-a3tp",
        bonus_field="mill_ball",
        draw_weekdays=frozenset(range(7)),  # daily
        first_draw=date(2026, 2, 22),
        eras=(Era(date(2026, 2, 22), 58, 5),),
    ),
)
