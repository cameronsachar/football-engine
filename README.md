# Football Engine

Live win probabilities for NFL and college football, from the betting line, score, game clock, and field position.

## Result

Brier score of 0.158 on held-out 2026 NFL games (178 games, about 3,900 game situations). A coin flip scores 0.25; lower is better.
This includes late-game situations, which are easier to predict.

## What is here

- `nfl2026_season_engine.html`, `cfb2026_engine.html`: the engines. Open either one in a browser; nothing to install.
- `python/nfl`, `python/cfb`: data extraction, rating fits, holdout tests, and season and playoff simulators.
- `tests`: regression and interface checks.

## Good to know

- The betting line is the main input. In backtests it was more accurate than the model that uses only team data.
- Ratings are a snapshot from late 2026 and do not update by themselves.
- The Python scripts and tests are published for reference. Several use fixed file paths from the original workspace, and the source data is not included, so they need edits before they run elsewhere.

## Data

NFL: nflverse. College: the public cfb-data repository by matthewrichey3317.

Built with AI assistance (Claude).
