"""
verify.py — Renball Research Standard check for this project
============================================================

Fails if any number in analysis.html (rendered), dashboard.html, slides.pptx,
methodology.md, social/ or config.json doesn't trace to data/data.json at
the precision shown — and if any deliverable is missing, stale or
inconsistent. See assets/build/renball_verify.py.

Add an ALLOW rule only for numbers that are not data claims (an illustrative
minute, a hypothetical effect size) and always say why. If a number IS a
data claim, put it in data.json via build.py instead.

Every matched number must also be anchored — unique in data.json, or next to
its sibling figures. A number that fails as WEAK (several different values
show as it) gets an ANCHORS rule: a regex around the number and the
data.json path it comes from; the verifier then checks it against that path.

Run:
    python code/verify.py              # numbers + standard
    python code/verify.py --report     # also list each matched number, its path + anchor
    python code/verify.py --static     # skip the headless render of analysis.html
"""

import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR.parents[1] / "assets" / "build"))

import renball_verify as V  # noqa: E402

ALLOW = [
    # (r"\b85th minute", "illustrative minute in the hook, not a data claim"),
    (r"\b835 Bundesliga penalties|\b72\.6%|\b74\.6%", "published figures of Kuß, Kluttig and Stoll, cited with a link"),
    (r"\b(?:1993|2005)\b", "years covered by the cited study"),
]

ANCHORS = [
    # Two minimum detectable effects: keeper fouls alone, and the main test.
    (r"(?:keeper fouls alone the limit is|kicks the minimum detectable effect is about|~)\s?12\.\d+ pp", "$.keeper.test.mde_pp"),
    (r"real drop (?:smaller than about|below) ~?\d\.\d+ pp", "$.primary.test.mde_pp"),
    (r"drop bigger than about \d\.\d+ pp", "$.robustness.tost.smallest_margin_pp"),
    (r"takes the penalty himself, \d+% go in", "$.primary.treatment.rate"),
    (r"For everyone else it's also \d+%", "$.primary.control.rate"),
    # The equivalence margins are shown as whole numbers of pp (±5 pp, "bigger than 5 pp").
    # The secondary margin comes first: the first rule whose span holds a number wins.
    (r"(?:looser|and(?: at)?|so does|even|and not within) ±?\s?\d+\s?pp", "$.robustness.tost_secondary.margin_pp"),
    (r"(?:margin fails too|so does ±\s?\d+\s?pp) \(p = \d\.\d+", "$.robustness.tost_secondary.p_tost"),
    (r"±\s?\d+(?:\.\d+)?\s?pp", "$.robustness.tost.margin_pp"),
    (r"(?:bigger than|exceeds(?: the)?|a drop of|Why|within) \d+ pp", "$.robustness.tost.margin_pp"),
    (r"[Gg]ap after all (?:of )?that: (?:about )?−?\d+(?:\.\d+)? pp", "$.robustness.adjusted.gap_pp"),
    (r"\d\.\d pp edge", "$.robustness.established.vs_other.diff_pp"),
    (r"as large as \d+(?:\.\d+)? pp", "$.robustness.tost.smallest_margin_pp"),
    (r"[Cc]hance he converts less:? \(?\d+(?:\.\d+)?%", "$.robustness.bayes.p_lower_pct"),
    (r"\d+(?:\.\d+)?% of the curve", "$.robustness.bayes.p_drop_beyond_margin_pct"),
    (r"(?<=over other takers, range )\d\.\d", "$.robustness.established.vs_other.ci_lo"),
    (r"(?<=over other takers, range \d\.\d lower to )\d\.\d", "$.robustness.established.vs_other.ci_hi"),
    (r"\d+\.\d% (?:chance )?that the drop", "$.robustness.bayes.p_drop_beyond_margin_pct"),
    (r"p = \*{0,2}\d\.\d+\*{0,2} \(one-tailed\)", "$.primary.test.p_value"),
    (r"[Mm]inimum detectable effect.{0,40}?\d+\.\d", "$.primary.test.mde_pp"),
]

if __name__ == "__main__":
    sys.exit(V.main(PROJECT_DIR, allow=ALLOW, anchors=ANCHORS, argv=sys.argv[1:]))
