# lottery-results

A static JSON feed of winning numbers for **Powerball**, **Mega Millions** and
**Millionaire for Life**. Lucky Numbers (and any other EVAPPS4U app) checks tickets
against it, so the apps never send traffic to official lottery sites.

Served by GitHub Pages at `https://results.edgestoneventures.com/` from `docs/`.

## How it works

```
data.ny.gov (official open data)
   │  GitHub Actions, 08:45 and 14:15 UTC daily (.github/workflows/update.yml)
   ▼
feed/build.py: fetch → validate → write docs/v1/*.json → commit if changed
   ▼
GitHub Pages: results.edgestoneventures.com/v1/latest.json
```

- **Source:** New York State Open Data (Socrata) datasets:
  - `d6yy-54nr` Powerball
  - `5xaw-6ayf` Mega Millions
  - `a4w9-a3tp` Millionaire for Life

  The datasets refresh about 08:35 UTC the morning after each draw.
- **Validation:** every draw is checked before anything is written:
  - the right number of balls, with no duplicates
  - every ball within the game's matrix for that date (Mega Ball 1-24 from 2025-04-08)
  - a real draw day, not in the future, no repeated dates

  **A draw that has already been published must never change or disappear.** If
  anything fails, the job writes nothing and opens a `feed-failure` issue.
- **No timestamps in the files**, so a run with no new draws changes nothing and makes no commit.

## Files (schema 1)

`v1/latest.json`: the last 30 draws per game, newest first.

```json
{
 "schema": 1,
 "source": {"name": "...", "url": "...", "note": "..."},
 "newest_draw": "2026-12-04",
 "games": {
  "powerball": {"name": "Powerball", "draws": [
   {"date": "2026-12-02", "numbers": [1, 28, 34, 39, 44], "bonus": 16, "multiplier": 4,
    "double_play": {"numbers": [5, 8, 17, 24, 66], "bonus": 12}}
  ]},
  "mega_millions": {"name": "Mega Millions", "draws": [{"date": "2026-12-04", "numbers": [10, 17, 23, 33, 49], "bonus": 13}]},
  "millionaire_for_life": {"name": "Millionaire for Life", "draws": [{"date": "2026-12-04", "numbers": [1, 20, 25, 45, 46], "bonus": 3}]}
 }
}
```

`v1/<game>.json`: every draw since 2025-01-01, oldest first, in the same draw format.

- `numbers` is sorted ascending. `bonus` is the Powerball, Mega Ball or Millionaire Ball.
- `multiplier` (Power Play, or Megaplier before 2025-04-08) and `double_play` appear only
  when the source publishes them. NY doesn't publish Mega Millions' built-in multiplier
  after the April 2025 redesign.
- Additive changes keep `schema: 1`. A breaking change gets a new `v2/` folder, and
  `v1/` stays up for old app versions.

## Run locally

```bash
python -m unittest -v        # validator tests
python -m feed.build --check # fetch and validate, write nothing
python -m feed.build         # update docs/v1/
```

Standard library only (Python 3.10+).

## Notes

- GitHub disables scheduled workflows after 60 days without repository activity.
  The daily results commits count as activity, so this only matters if the source stops updating.
- Not affiliated with any lottery. The data is an unofficial copy for convenience.
  Always verify with the official lottery.
