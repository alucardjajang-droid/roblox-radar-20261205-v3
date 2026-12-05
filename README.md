# Undervisited Radar V3 — Roblox Breakout Ranker

[![Bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/alucardjajang-droid/roblox-radar-20261205-v3/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard)
[![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/alucardjajang-droid/roblox-radar-20261205-v3/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard)

An offline program that reads one JSON snapshot of Roblox games and ranks
the undervisited ones (fewer than 25,000 visits) most likely to break out —
reaching 100,000 total visits within 30 days — most likely first.

## How it works

- **Platform growth** over all games in the snapshot sets how many ids to
  emit: below 1.08 nothing is expected to break out (empty list), 1.08–1.30
  emits 3, 1.30–1.55 emits 6, 1.55 and above emits 10.
- Each eligible game is scored from a **robust level** (median of the last
  7 days' positive daily visits, with the single largest day dropped so a
  one-day spike cannot inflate it) and a **robust Theil–Sen slope** of log
  daily visits (median pairwise slope, immune to spike days), plus the
  slope relative to the platform, favourites ratio and session length,
  minus a **decay penalty** for games whose last 3 days fade against the
  3 before them, all times a gentle reliability multiplier for games with
  few positive days.
- Games are ranked by score descending, ties by id ascending.

Dev result: **92/100** (example 4/4, practice 88/96) with the kit checker.

## Usage

```bash
python3 main.py                 # every *.in in /input -> matching *.out in /output
python3 main.py <input> <output>  # process one snapshot file
```

Output is one JSON object plus a newline: `{"ranked": ["g123", "g45"]}`.

## License

MIT
