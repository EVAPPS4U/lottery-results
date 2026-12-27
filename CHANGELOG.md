# Changelog

All notable changes to the results feed are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- The failure issue @mentions `robodevguy`, so GitHub always notifies that
  account (and emails it) even if it isn't watching the repo.
- Feed builder (`feed/build.py`) that pulls Powerball, Mega Millions and
  Millionaire for Life winning numbers from NY Open Data, validates every draw
  against the game's matrix and draw days, and refuses to change or drop an
  already-published draw.
- Schema 1 files: `docs/v1/latest.json` and one history file per game since 2025.
- Daily GitHub Actions update with a `feed-failure` issue on errors.
- GitHub Pages site at `results.edgestoneventures.com`.

[Unreleased]: https://github.com/EVAPPS4U/lottery-results/commits/main
