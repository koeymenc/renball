"""How many players would look "clutch" if nobody were?

Draws players whose goals land at random among all priced goals, builds the
same kind of 95% resampling interval as build.py, and counts how often it sits
wholly above or wholly below zero. A simplified check: goals (not matches) are
resampled and the goal prices are held fixed. Reads data/data.json only.
"""
import json
from pathlib import Path

import numpy as np

DATA = json.loads((Path(__file__).resolve().parents[1] / "data" / "data.json").read_text(encoding="utf-8"))
SIMS, RESAMPLES = 6000, 600

cells = DATA["goal_values"]["matrix"]
ep = np.array([[(c or {}).get("ep") or 0 for c in row] for row in cells], float)
goals = np.array([[(c or {}).get("goals") or 0 for c in row] for row in cells], float)
average = (ep * goals).sum(1) / np.maximum(goals.sum(1), 1)      # per scoreline change
premium = (ep - average[:, None]).ravel()
share = (goals / goals.sum()).ravel()

rng = np.random.default_rng(2026)
print("involvements  above zero  below zero   (share of players with no timing skill)")
for n in (20, 30, 50, 100):
    above = below = 0
    for _ in range(SIMS):
        sample = rng.choice(premium, n, p=share)
        lo, hi = np.percentile(rng.poisson(1, (RESAMPLES, n)) @ sample, [2.5, 97.5])
        above += lo > 0
        below += hi < 0
    print(f"{n:12d}  {above / SIMS:10.1%}  {below / SIMS:10.1%}")
