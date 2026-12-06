"""Fetch official winning numbers, validate them, and write the static JSON feed.

Usage:
    python -m feed.build            # fetch from data.ny.gov and update docs/v1/
    python -m feed.build --check    # fetch and validate only; write nothing

Exits non-zero, writing nothing, if anything fails validation or if the source
changed a draw we already published. A human then looks before anything is
overwritten. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

from .games import GAMES, HISTORY_START, Game

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "v1"
SCHEMA = 1
LATEST_PER_GAME = 30
SOURCE = {
    "name": "New York State Open Data (data.ny.gov)",
    "url": "https://data.ny.gov/",
    "note": "Unofficial copy for ticket checking. Always verify with the official lottery.",
}
USER_AGENT = "lottery-results-feed/1 (+https://github.com/EVAPPS4U/lottery-results)"


class FeedError(Exception):
    pass


def fetch_rows(game: Game) -> list[dict]:
    query = urllib.parse.urlencode({
        "$where": f"draw_date >= '{HISTORY_START.isoformat()}'",
        "$order": "draw_date ASC",
        "$limit": "50000",
    })
    url = f"https://data.ny.gov/resource/{game.dataset}.json?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def parse_draw(game: Game, row: dict) -> dict:
    """Turn one source row into a feed draw, or raise FeedError."""
    try:
        d = date.fromisoformat(row["draw_date"][:10])
        nums = [int(x) for x in row["winning_numbers"].split()]
    except (KeyError, ValueError) as e:
        raise FeedError(f"{game.id}: unreadable row {row!r}: {e}") from e

    if game.bonus_field is None:
        if len(nums) != game.white_count + 1:
            raise FeedError(f"{game.id} {d}: expected {game.white_count + 1} numbers, got {nums}")
        whites, bonus = nums[:-1], nums[-1]
    else:
        whites = nums
        try:
            bonus = int(row[game.bonus_field])
        except (KeyError, ValueError) as e:
            raise FeedError(f"{game.id} {d}: missing {game.bonus_field}") from e

    validate(game, d, whites, bonus)
    draw = {"date": d.isoformat(), "numbers": sorted(whites), "bonus": bonus}
    if row.get("multiplier"):
        try:
            draw["multiplier"] = int(row["multiplier"])
        except ValueError:
            raise FeedError(f"{game.id} {d}: bad multiplier {row['multiplier']!r}")
    if row.get("double_play_winning_numbers"):
        dp = [int(x) for x in row["double_play_winning_numbers"].split()]
        if len(dp) != game.white_count + 1:
            raise FeedError(f"{game.id} {d}: bad Double Play numbers {dp}")
        validate(game, d, dp[:-1], dp[-1], label="Double Play")
        draw["double_play"] = {"numbers": sorted(dp[:-1]), "bonus": dp[-1]}
    return draw


def validate(game: Game, d: date, whites: list[int], bonus: int, label: str = "") -> None:
    where = f"{game.id} {d}{' ' + label if label else ''}"
    if d < game.first_draw:
        raise FeedError(f"{where}: before the game's first draw {game.first_draw}")
    if d.weekday() not in game.draw_weekdays:
        raise FeedError(f"{where}: {d:%A} is not a draw day")
    era = game.era_for(d)
    if len(whites) != game.white_count:
        raise FeedError(f"{where}: expected {game.white_count} white balls, got {whites}")
    if len(set(whites)) != len(whites):
        raise FeedError(f"{where}: duplicate white balls {whites}")
    if not all(1 <= n <= era.white_max for n in whites):
        raise FeedError(f"{where}: white ball outside 1-{era.white_max}: {whites}")
    if not 1 <= bonus <= era.bonus_max:
        raise FeedError(f"{where}: bonus ball {bonus} outside 1-{era.bonus_max}")


def build_game(game: Game, rows: list[dict], today: date) -> list[dict]:
    draws = [parse_draw(game, r) for r in rows]
    dates = [x["date"] for x in draws]
    if len(set(dates)) != len(dates):
        raise FeedError(f"{game.id}: the source lists a draw date twice")
    if any(date.fromisoformat(x) > today for x in dates):
        raise FeedError(f"{game.id}: the source has a draw dated in the future")
    return sorted(draws, key=lambda x: x["date"])


def check_against_published(game_id: str, new: list[dict], old: list[dict]) -> None:
    """Published draws must never silently change or disappear."""
    new_by_date = {x["date"]: x for x in new}
    for draw in old:
        if draw["date"] < HISTORY_START.isoformat():
            continue
        got = new_by_date.get(draw["date"])
        if got is None:
            raise FeedError(f"{game_id} {draw['date']}: published draw is missing from the source")
        if got != draw:
            raise FeedError(f"{game_id} {draw['date']}: source changed a published draw: {draw} -> {got}")


def load(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def write(path: Path, data: dict) -> bool:
    text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8", newline="\n")  # identical bytes on Windows and CI
    return True


def run(fetch=fetch_rows, out: Path = OUT, today: date | None = None, check_only: bool = False) -> list[str]:
    today = today or datetime.now(timezone.utc).date()
    results: dict[str, list[dict]] = {}
    for game in GAMES:
        draws = build_game(game, fetch(game), today)
        old = load(out / f"{game.id}.json")
        if old:
            check_against_published(game.id, draws, old["draws"])
        results[game.id] = draws
    if check_only:
        return []

    out.mkdir(parents=True, exist_ok=True)
    changed = []
    newest = max(d["date"] for draws in results.values() for d in draws)
    for game in GAMES:
        doc = {"schema": SCHEMA, "game": game.id, "name": game.name, "source": SOURCE,
               "draws": results[game.id]}
        if write(out / f"{game.id}.json", doc):
            changed.append(f"{game.id}.json")
    # latest.json carries no timestamp of its own, so an unchanged run changes nothing.
    latest = {
        "schema": SCHEMA,
        "source": SOURCE,
        "newest_draw": newest,
        "games": {
            g.id: {"name": g.name, "draws": results[g.id][-LATEST_PER_GAME:][::-1]}
            for g in GAMES
        },
    }
    if write(out / "latest.json", latest):
        changed.append("latest.json")
    return changed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    args = ap.parse_args()
    try:
        changed = run(check_only=args.check)
    except FeedError as e:
        print(f"FEED ERROR: {e}", file=sys.stderr)
        return 1
    print("changed: " + (", ".join(changed) if changed else "nothing"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
