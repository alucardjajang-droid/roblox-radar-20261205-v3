"""Undervisited Radar V3 — rank Roblox games most likely to break out.

Reads one JSON snapshot of Roblox games and writes the ids of the games
most likely to reach 100,000 total visits (snapshot visits + 30 days after),
most likely first, at most 10 ids.

Usage:
  python3 main.py                 read every *.in in /input, write *.out to /output
  python3 main.py <input> <output>   process that one file

Algorithm (see the design brief):
  * Platform growth pg over ALL games (last-3-days total / first-3-days
    total) sets the pick count: pg < 1.08 -> 0 picks, < 1.30 -> 3,
    < 1.55 -> 6, otherwise 10.
  * Each eligible game (visits < 25,000) is scored from a robust level
    (median of the last 7 days' positive counts, largest dropped when
    there are 4+ values), a robust Theil-Sen slope of log daily visits
    (0 when fewer than 4 positive days, capped at 0.25), the slope
    relative to the platform slope, favourites ratio, session length,
    minus a decay penalty for fading games, all times a gentle
    reliability multiplier for games with few positive days.
  * Games are ranked by score descending, ties by id ascending.
"""

import json
import math
import statistics
import sys
from pathlib import Path

ELIGIBLE_VISITS = 25000
MAX_PICKS = 10
WINDOW = 14
LAST_DAYS = 7
SLOPE_CAP = 0.25
LEVEL_WEIGHT = 2.0
SLOPE_WEIGHT = 8.0
REL_SLOPE_WEIGHT = 8.0
FAV_WEIGHT = 4.0
SESS_WEIGHT = 0.05
DECAY_WEIGHT = 2.0
DECAY_CAP = 1.5
MIN_POSITIVE_DAYS_FOR_SLOPE = 4


def pick_count(pg):
    """How many ids to emit, from the platform growth rate."""
    if pg < 1.08:
        return 0
    if pg < 1.30:
        return 3
    if pg < 1.55:
        return 6
    return MAX_PICKS


def platform_growth(games):
    """last-3-days total / first-3-days total, over ALL games."""
    last3 = 0
    first3 = 0
    for game in games:
        dv = game["daily_visits"]
        last3 += sum(dv[-3:])
        first3 += sum(dv[:3])
    if first3 > 0:
        return last3 / first3
    if last3 == 0:
        return 0.0
    return 1.5


def robust_level(dv):
    """Median of the positive counts in the last 7 days.

    When there are 4 or more positive values, the single largest is
    dropped first, so a one-day spike cannot inflate the level.
    """
    recent = [c for c in dv[-LAST_DAYS:] if c > 0]
    if not recent:
        return 0
    if len(recent) >= 4:
        recent = sorted(recent)
        recent = recent[:-1]
    return statistics.median(recent)


def theil_sen_slope(dv):
    """Median pairwise slope of log daily visits (Theil-Sen).

    Day index is the position in the 14-day window (0 oldest, 13 most
    recent). Returns 0 when fewer than 4 days have a positive count.
    """
    points = [(i, math.log(c)) for i, c in enumerate(dv) if c > 0]
    if len(points) < MIN_POSITIVE_DAYS_FOR_SLOPE:
        return 0.0
    slopes = []
    for a in range(len(points)):
        for b in range(a + 1, len(points)):
            slopes.append((points[b][1] - points[a][1]) / (points[b][0] - points[a][0]))
    return min(statistics.median(slopes), SLOPE_CAP)


def decay_penalty(dv, n):
    """Penalty for a game whose last 3 days fade vs the 3 before them.

    Only applies with 7 or more positive days. A game still rising takes
    no penalty; a game whose last-3 mean is half the previous-3 mean
    takes about 1.4.
    """
    if n < 7:
        return 0.0
    m1 = sum(dv[-3:]) / 3.0
    m0 = sum(dv[-6:-3]) / 3.0
    if m0 <= 0 or m1 <= 0:
        return 0.0
    ratio = m1 / m0
    if ratio >= 1:
        return 0.0
    return DECAY_WEIGHT * min(DECAY_CAP, -math.log(ratio))


def reliability(n):
    """Gentle multiplier on the whole score for few positive days."""
    if n <= 1:
        return 0.6
    if n == 2:
        return 0.75
    if n == 3:
        return 0.9
    return 1.0


def score_game(game, plat):
    """Score one eligible game."""
    dv = game["daily_visits"]
    visits = game["visits"]
    n = sum(1 for c in dv if c > 0)
    level = robust_level(dv)
    slope = theil_sen_slope(dv)
    fav = game["favorites"] / visits if visits > 0 else 0.0
    sess = game["avg_session_min"]
    penalty = decay_penalty(dv, n)
    raw = (
        math.log(max(level, 1)) * LEVEL_WEIGHT
        + slope * SLOPE_WEIGHT
        + (slope - plat) * REL_SLOPE_WEIGHT
        + fav * FAV_WEIGHT
        + sess * SESS_WEIGHT
        - penalty
    )
    return raw * reliability(n)


def rank_snapshot(data):
    """Return the ranked list of game ids for one snapshot."""
    games = data.get("games", [])
    # De-duplicate input ids, first occurrence wins.
    seen = set()
    unique = []
    for game in games:
        gid = game["id"]
        if gid in seen:
            continue
        seen.add(gid)
        unique.append(game)
    pg = platform_growth(unique)
    k = pick_count(pg)
    if k == 0:
        return []
    plat = math.log(max(pg, 0.5)) / 13.0
    scored = []
    for game in unique:
        if game["visits"] >= ELIGIBLE_VISITS:
            continue
        scored.append((score_game(game, plat), game["id"]))
    # Score descending, ties by id ascending (plain string comparison).
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for _, gid in scored[:k]]


def process_file(input_path, output_path):
    """Read one snapshot file, write its ranked answer."""
    data = json.loads(Path(input_path).read_text(encoding="utf-8"))
    ranked = rank_snapshot(data)
    output_path = Path(output_path)
    if output_path.parent != Path(""):
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps({"ranked": ranked}) + "\n", encoding="utf-8")


def main(argv):
    if len(argv) == 1:
        input_dir = Path("/input")
        output_dir = Path("/output")
        output_dir.mkdir(parents=True, exist_ok=True)
        for input_path in sorted(input_dir.glob("*.in")):
            output_path = output_dir / (input_path.stem + ".out")
            process_file(input_path, output_path)
    elif len(argv) == 3:
        process_file(argv[1], argv[2])
    else:
        raise SystemExit("usage: main.py [<input> <output>]")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
