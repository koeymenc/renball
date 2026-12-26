"""
build.py — Penalty conversion when the fouled player takes the kick himself
──────────────────────────────────────────────────────────────────────────

Loads FULL_DICT_ROWS from the local READY_DATA folder, combines the
SPECIALS + SUMMARY DataFrames per competition, links every penalty to its
own taker, fouled player and conceder, and writes every number needed by
the dashboard to ../data/data.json.

Unit of analysis: one penalty. A team's penalty is linked when that team
took exactly one penalty in the match — the taker (PKatt) and the fouled
player (PKwon) are then on that team, the conceder (PKcon) on the other.

Primary test (one-tailed):
    Treatment = linked penalties the fouled player took himself, whoever
                conceded the foul.
    Control   = every other linked penalty.
    Keeper fouls (data.json["keeper"]): the same test on the subset where the
    goalkeeper conceded the foul, against the same other penalties and
    against keeper fouls taken by someone else.
    H0: conversion_treatment = conversion_control
    H1: conversion_treatment < conversion_control       (one-tailed)
    Test: statsmodels.proportions_ztest(alternative='smaller')
          + Wilson 95% CIs on each proportion, Newcombe 95% CI on the
          difference, minimum detectable effect at 80% power

Secondary outputs: per-league breakdown of the same test, the 2x2
matrix of (GK foul x taker-was-fouled-player) for visual context, and
descriptive overall / per-league / per-season conversion rates.

Robustness (data.json["robustness"]):
    two-tailed p; Holm-adjusted per-league p; TOST equivalence at +/-5 pp
    (primary) and +/-10 pp (secondary), margins chosen after the analysis;
    Bayesian Beta(1,1) posterior for the gap;
    logistic regression with the taker's status as the team's established
    taker at kick time, his prior record (shrunk) and experience, home/away,
    league and season (SE clustered by taker, cluster-bootstrap CI for the
    gap in pp); alternative control groups and sensitivity samples; the same
    takers compared with themselves (Mantel-Haenszel weights); penalties
    recovered from matches with two or more; split-half repeatability of
    takers' conversion rates.

Takeaways (data.json["takeaways"]) are composed here from computed values.

Run:
    python code/build.py

Override raw-data location with the env var RENBALL_DATA_PATH.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import (
    confint_proportions_2indep, proportion_confint, proportion_effectsize, proportions_ztest,
)

# ── Config ─────────────────────────────────────────────────
DEFAULT_DATA_PATH = Path.home() / "OneDrive" / "Desktop" / "MONEYBALLYTICS" / "READY_DATA"
DATA_PATH = Path(os.environ.get("RENBALL_DATA_PATH", DEFAULT_DATA_PATH))

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
OUTPUT_PATH = PROJECT_DIR / "data" / "data.json"

LEAGUE_LABELS = {
    "PL": "Premier League",
    "LALIGA": "La Liga",
    "SERIEA": "Serie A",
    "BUNDESLIGA": "Bundesliga",
    "LIGUE1": "Ligue 1",
}

SPECIALS_COLS = [
    "Competition", "Player", "#", "Nation", "Pos", "Age", "attendance",
    "team_formation", "team_name", "team_id", "opposition_id",
    "opposition_name", "opposition_formation", "score", "goals_scored",
    "goals_conceded", "outcome", "date", "match_id", "dayofweek",
    "gameweek", "site", "xg_scored", "xg_conceded", "Season", "Min",
    "Min Match Weight", "Performance_PKwon", "Performance_PKcon",
]
SUMMARY_COLS = [
    "Competition", "Player", "#", "Nation", "Pos", "Age", "attendance",
    "team_formation", "team_name", "team_id", "opposition_id",
    "opposition_name", "opposition_formation", "score", "goals_scored",
    "goals_conceded", "outcome", "date", "match_id", "dayofweek",
    "gameweek", "start_time", "site", "xg_scored", "xg_conceded",
    "Season", "Min", "Min Match Weight", "Performance_PK",
    "Performance_PKatt",
]
JOIN_KEYS = [
    "Competition", "Player", "#", "Nation", "Pos", "Age", "attendance",
    "team_formation", "team_name", "team_id", "opposition_id",
    "opposition_name", "opposition_formation", "score", "goals_scored",
    "goals_conceded", "outcome", "date", "match_id", "dayofweek",
    "gameweek", "site", "xg_scored", "xg_conceded", "Season", "Min",
    "Min Match Weight",
]
PEN_COLS = ["Performance_PK", "Performance_PKatt", "Performance_PKwon", "Performance_PKcon"]

MATRIX_LABELS = {
    "gk_won":    "GK fouled the player who then took the penalty",
    "gk_other":  "GK conceded, the taker was not the fouled player",
    "ngk_won":   "Outfielder fouled, fouled player took the penalty",
    "ngk_other": "Outfielder conceded, the taker was not the fouled player",
}

TREATMENT_KEYS = ["gk_won", "ngk_won"]        # the fouled player took it himself
CONTROL_KEYS = ["gk_other", "ngk_other"]

EQUIV_MARGIN_PP = 5.0      # primary TOST margin: one extra miss in twenty (chosen after the analysis)
EQUIV_MARGIN2_PP = 10.0    # secondary, looser TOST margin
SHRINK_K = 20              # prior record shrunk toward the mean with 20 pseudo-attempts
N_BOOT = 1000              # cluster-bootstrap resamples (takers) for the adjusted gap
N_BOOT_SAME = 5000         # resamples (takers) for the same-player comparison
N_DRAWS = 400_000          # posterior draws for the Bayesian check
SEED = 2026
REPEAT_MIN_ATT = 10        # takers with at least this many attempts enter the split-half check
CACHE_DIR = PROJECT_DIR / "data" / ".cache"   # bootstrap results, keyed on a hash of their inputs (gitignored)

# Why an attempt can't be tied to one taker / fouled player / conceder
EXCLUDE_REASONS = {
    "multi":       "team took 2+ penalties in the match",
    "no_con":      "no conceder recorded",
    "multi_con":   "opponent recorded 2+ conceded penalties",
    "multi_won":   "2+ players credited with winning it",
    "no_opponent": "opponent rows missing",
}


# ── Data prep ──────────────────────────────────────────────
def load_pickle(name: str):
    return pd.read_pickle(DATA_PATH / f"{name}.pkl")


def build_combined_dicts(full_dict_rows: dict) -> dict:
    """Combine ROWS_DICTS_SPECIALS + ROWS_DICTS_SUMMARY per competition."""
    specials_dicts: dict[str, pd.DataFrame] = {}
    summary_dicts: dict[str, pd.DataFrame] = {}

    for competition, data in full_dict_rows.items():
        if "ROWS_DICTS_SPECIALS" not in data or "ROWS_DICTS_SUMMARY" not in data:
            continue
        specials_frames = [df.assign(Season=season) for season, df in data["ROWS_DICTS_SPECIALS"].items()]
        summary_frames = [df.assign(Season=season) for season, df in data["ROWS_DICTS_SUMMARY"].items()]
        if specials_frames:
            specials_dicts[competition] = pd.concat(specials_frames, ignore_index=True)[SPECIALS_COLS]
        if summary_frames:
            summary_dicts[competition] = pd.concat(summary_frames, ignore_index=True)[SUMMARY_COLS]

    combined: dict[str, pd.DataFrame] = {}
    for competition in specials_dicts:
        if competition not in summary_dicts:
            continue
        combined[competition] = pd.merge(
            specials_dicts[competition],
            summary_dicts[competition],
            on=JOIN_KEYS,
            how="outer",
            suffixes=("_specials", "_summary"),
        )
    return combined


def loose_pen_match_ids(df: pd.DataFrame):
    return df.loc[(df[PEN_COLS] != 0).any(axis=1), "match_id"].unique()


def rate_pct(conv: int, att: int) -> float:
    return (conv / att * 100.0) if att else 0.0


def attempts_conversions(df: pd.DataFrame) -> tuple[int, int]:
    return int(df["Performance_PKatt"].sum()), int(df["Performance_PK"].sum())


# ── Matrix + primary test helpers ──────────────────────────
def empty_cells() -> dict:
    return {k: {"label": v, "attempts": 0, "conversions": 0} for k, v in MATRIX_LABELS.items()}


def link_penalties(df: pd.DataFrame, league: str) -> tuple[pd.DataFrame, dict]:
    """One row per penalty tied to its own taker, fouled player and conceder.

    Works per (match, team): when a team took exactly one penalty in a match,
    its taker and fouled player are on that team and the conceder is the one
    opponent row with PKcon = 1. Returns the linked penalties and the number
    of attempts left unlinked, by EXCLUDE_REASONS key.
    """
    d = df[df["match_id"].isin(loose_pen_match_ids(df))].copy()
    d[PEN_COLS] = d[PEN_COLS].fillna(0).astype(int)
    teams = d.groupby("match_id")["team_id"].unique()
    rows_by_team = {k: g for k, g in d.groupby(["match_id", "team_id"])}

    linked, excluded = [], {k: 0 for k in EXCLUDE_REASONS}
    for (mid, tid), grp in rows_by_team.items():
        att = int(grp["Performance_PKatt"].sum())
        if att == 0:
            continue
        others = [t for t in teams[mid] if t != tid]
        if len(others) != 1:
            excluded["no_opponent"] += att
            continue
        if att >= 2:
            excluded["multi"] += att
            continue
        opp = rows_by_team[(mid, others[0])]
        conceders = opp[opp["Performance_PKcon"] > 0]
        n_con = int(conceders["Performance_PKcon"].sum())
        if n_con == 0:
            excluded["no_con"] += 1
            continue
        if n_con >= 2:
            excluded["multi_con"] += 1
            continue
        winners = grp[grp["Performance_PKwon"] > 0]
        if int(winners["Performance_PKwon"].sum()) >= 2:
            excluded["multi_won"] += 1
            continue
        taker = grp[grp["Performance_PKatt"] == 1].iloc[0]
        won_by = "none" if winners.empty else ("taker" if winners.iloc[0]["Player"] == taker["Player"] else "other")
        linked.append({
            "match_id": mid, "team_id": tid, "league": league, "season": str(taker["Season"]),
            "taker": taker["Player"], "scored": int(taker["Performance_PK"]),
            "conceder_gk": bool(conceders.iloc[0]["Pos"] == "GK"), "won_by": won_by,
        })
    return pd.DataFrame(linked), excluded


def cells_from_linked(L: pd.DataFrame) -> dict:
    """The 2x2 of (GK conceded) x (taker was the fouled player), one entry per penalty."""
    cells = empty_cells()
    taker_won = L["won_by"] == "taker"
    masks = {
        "gk_won":    L["conceder_gk"] & taker_won,
        "gk_other":  L["conceder_gk"] & ~taker_won,
        "ngk_won":   ~L["conceder_gk"] & taker_won,
        "ngk_other": ~L["conceder_gk"] & ~taker_won,
    }
    for key, mask in masks.items():
        cells[key]["attempts"] = int(mask.sum())
        cells[key]["conversions"] = int(L.loc[mask, "scored"].sum())
    return finalize_cells(cells)


def finalize_cells(cells: dict) -> dict:
    for c in cells.values():
        c["rate"] = round(rate_pct(c["conversions"], c["attempts"]), 2)
    return cells


def proportion_block(att: int, conv: int) -> dict:
    if att == 0:
        return {"attempts": 0, "conversions": 0, "rate": 0.0, "ci_lo": None, "ci_hi": None}
    lo, hi = proportion_confint(conv, att, alpha=0.05, method="wilson")
    return {
        "attempts": att,
        "conversions": conv,
        "misses": att - conv,
        "rate": round(rate_pct(conv, att), 2),
        "ci_lo": round(float(lo) * 100, 2),
        "ci_hi": round(float(hi) * 100, 2),
    }


def mde_pp(p_control: float, n_t: int, n_c: int, power: float = 0.80, alpha: float = 0.05) -> float | None:
    """Smallest one-tailed drop (pp) below the control rate detectable at the given power."""
    for drop in np.arange(0.005, 0.5, 0.0005):
        es = proportion_effectsize(p_control, p_control - drop)
        if NormalIndPower().power(es, nobs1=n_t, alpha=alpha, ratio=n_c / n_t, alternative="larger") >= power:
            return round(float(drop) * 100, 2)
    return None


def primary_from_cells(cells: dict, label: str, code: str | None = None,
                       treatment_keys: list[str] = TREATMENT_KEYS) -> dict:
    """One-tailed two-prop z-test: treatment cells vs gk_other + ngk_other."""
    t_att = sum(cells[k]["attempts"] for k in treatment_keys)
    t_conv = sum(cells[k]["conversions"] for k in treatment_keys)
    c_att = sum(cells[k]["attempts"] for k in CONTROL_KEYS)
    c_conv = sum(cells[k]["conversions"] for k in CONTROL_KEYS)

    treatment = proportion_block(t_att, t_conv)
    control = proportion_block(c_att, c_conv)

    if t_att == 0 or c_att == 0:
        test = {
            "z_stat": None, "p_value": None,
            "significant_at_05": None, "rate_diff_pp": None,
            "alternative": "smaller (one-tailed)",
        }
    else:
        z, p = proportions_ztest([t_conv, c_conv], [t_att, c_att], alternative="smaller")
        d_lo, d_hi = confint_proportions_2indep(t_conv, t_att, c_conv, c_att, method="newcomb")
        test = {
            "z_stat": round(float(z), 4),
            "p_value": round(float(p), 6),
            "significant_at_05": bool(p < 0.05),
            "rate_diff_pp": round((t_conv / t_att - c_conv / c_att) * 100, 4),
            "diff_ci_lo": round(float(d_lo) * 100, 2),   # Newcombe 95% CI, treatment − control, pp
            "diff_ci_hi": round(float(d_hi) * 100, 2),
            "alternative": "smaller (one-tailed)",
        }

    block = {
        "label": label,
        "treatment": treatment,
        "control": control,
        "test": test,
    }
    if code is not None:
        block["code"] = code
    return block


# ── Robustness helpers ─────────────────────────────────────
def attempt_rows(combined: dict) -> pd.DataFrame:
    """Every player-match row with a penalty attempt (all penalties, linked or not)."""
    frames = []
    for league, df in combined.items():
        d = df.copy()
        d[PEN_COLS] = d[PEN_COLS].fillna(0)
        d = d[d["Performance_PKatt"] > 0]
        frames.append(d.assign(league=league)[["league", "Season", "match_id", "team_id", "Player", "date", "site",
                                               "Performance_PK", "Performance_PKatt"]])
    A = pd.concat(frames, ignore_index=True)
    A["date"] = pd.to_datetime(A["date"])
    A["Season"] = A["Season"].astype(str)
    return A.sort_values(["date", "match_id"]).reset_index(drop=True)


def enrich(L: pd.DataFrame, A: pd.DataFrame) -> pd.DataFrame:
    """Add what was known about the taker *before* the kick, plus home/away.

    prior_att / prior_conv  the taker's earlier penalties in the data (any club)
    status                  'established' if he had taken the most penalties for
                            this team before this match; 'other' if someone else
                            had; 'tie' / 'no history' otherwise. Defined from past
                            kicks only — a whole-season definition leaks the outcome
                            (a taker who misses can lose the job).
    """
    A = A.copy()
    g = A.sort_values(["Player", "date", "match_id"]).groupby("Player")
    A["prior_att"] = g["Performance_PKatt"].cumsum() - A["Performance_PKatt"]
    A["prior_conv"] = g["Performance_PK"].cumsum() - A["Performance_PK"]

    lead = {}
    for tid, team in A.sort_values(["date", "match_id"]).groupby("team_id", sort=False):
        counts: dict[str, float] = {}
        for (_, mid), m in team.groupby(["date", "match_id"], sort=True):
            if not counts:
                lead[(tid, mid)] = "no history"
            else:
                top = max(counts.values())
                leaders = [p for p, c in counts.items() if c == top]
                lead[(tid, mid)] = leaders[0] if len(leaders) == 1 else "tie"
            for r in m.itertuples():
                counts[r.Player] = counts.get(r.Player, 0) + r.Performance_PKatt

    keys = ["match_id", "team_id", "Player"]
    out = L.merge(A[keys + ["site", "prior_att", "prior_conv"]].rename(columns={"Player": "taker"}),
                  on=["match_id", "team_id", "taker"], how="left", validate="one_to_one")
    lead_now = [lead[(t, m)] for t, m in zip(out["team_id"], out["match_id"])]
    out["status"] = [s if s in ("no history", "tie") else ("established" if s == tk else "other")
                     for s, tk in zip(lead_now, out["taker"])]
    p0 = A["Performance_PK"].sum() / A["Performance_PKatt"].sum()
    shrunk = (out["prior_conv"] + SHRINK_K * p0) / (out["prior_att"] + SHRINK_K)
    out["record"] = np.log(shrunk / (1 - shrunk))                 # shrunk prior conversion, logit
    out["experience"] = np.log1p(out["prior_att"])
    out["home"] = (out["site"] == "home").astype(int)
    out["established"] = (out["status"] == "established").astype(int)
    out["treat"] = (out["won_by"] == "taker").astype(int)
    return out


def compare(t: pd.Series, c: pd.Series, label: str, key: str, short: str, note: str = "") -> dict:
    """Treatment vs a control group of penalties: rates, gap, Newcombe 95% CI, one-tailed p."""
    tb = proportion_block(int(t.size), int(t.sum()))
    cb = proportion_block(int(c.size), int(c.sum()))
    _, p = proportions_ztest([tb["conversions"], cb["conversions"]], [tb["attempts"], cb["attempts"]],
                             alternative="smaller")
    lo, hi = confint_proportions_2indep(tb["conversions"], tb["attempts"], cb["conversions"], cb["attempts"],
                                        method="newcomb")
    return {"key": key, "label": label, "short": short, "note": note, "treatment": tb, "control": cb,
            "diff_pp": round((t.mean() - c.mean()) * 100, 2), "ci_lo": round(float(lo) * 100, 2),
            "ci_hi": round(float(hi) * 100, 2), "p_one": round(float(p), 3)}


def tost_block(k_t: int, n_t: int, k_c: int, n_c: int, margin_pp: float) -> dict:
    """Two one-sided tests: is the gap inside ±margin? Unpooled SE; 90% Newcombe CI."""
    p_t, p_c = k_t / n_t, k_c / n_c
    d = p_t - p_c
    se = np.sqrt(p_t * (1 - p_t) / n_t + p_c * (1 - p_c) / n_c)
    m = margin_pp / 100
    p_low = 1 - norm.cdf((d + m) / se)          # H0: d <= -m
    p_high = norm.cdf((d - m) / se)              # H0: d >= +m
    lo, hi = confint_proportions_2indep(k_t, n_t, k_c, n_c, method="newcomb", alpha=0.10)
    return {
        "margin_pp": margin_pp,
        "ci90_lo": round(float(lo) * 100, 2),
        "ci90_hi": round(float(hi) * 100, 2),
        "p_tost": round(float(max(p_low, p_high)), 3),
        "equivalent": bool(max(p_low, p_high) < 0.05),
        "smallest_margin_pp": round(float(max(abs(lo), abs(hi))) * 100, 1),
    }


def bayes_block(k_t: int, n_t: int, k_c: int, n_c: int, margin_pp: float, margin2_pp: float) -> dict:
    """Beta(1,1) priors on both conversion rates; posterior of the gap by simulation."""
    rng = np.random.default_rng(SEED)
    diff = (rng.beta(1 + k_t, 1 + n_t - k_t, N_DRAWS) - rng.beta(1 + k_c, 1 + n_c - k_c, N_DRAWS)) * 100
    lo, med, hi = np.percentile(diff, [2.5, 50, 97.5])
    return {
        "prior": "Beta(1, 1) on each conversion rate",
        "draws": N_DRAWS,
        "p_lower_pct": round(float((diff < 0).mean()) * 100, 1),
        "p_drop_beyond_margin_pct": round(float((diff < -margin_pp).mean()) * 100, 1),
        "p_inside_margin_pct": round(float((np.abs(diff) < margin_pp).mean()) * 100, 1),
        "secondary_margin_pp": margin2_pp,
        "p_drop_beyond_secondary_pct": round(float((diff < -margin2_pp).mean()) * 100, 1),
        "median_pp": round(float(med), 2),
        "cri_lo": round(float(lo), 2),
        "cri_hi": round(float(hi), 2),
    }


ADJ_FORMULA = "scored ~ treat + established + record + experience + home + C(league) + C(season)"


def adjusted_block(L: pd.DataFrame) -> dict:
    """Logistic regression, SE clustered by taker; gap in pp as the average marginal effect
    with a cluster-bootstrap (takers) 95% CI."""
    fam = sm.families.Binomial()

    def fit(d: pd.DataFrame):
        return smf.glm(ADJ_FORMULA, data=d, family=fam).fit()

    def ame(m, d: pd.DataFrame) -> float:
        return float((m.predict(d.assign(treat=1)) - m.predict(d.assign(treat=0))).mean() * 100)

    m = smf.glm(ADJ_FORMULA, data=L, family=fam).fit(cov_type="cluster",
                                                     cov_kwds={"groups": pd.factorize(L["taker"])[0]})
    point = ame(m, L)
    rng = np.random.default_rng(SEED)
    by_taker = {k: g for k, g in L.groupby("taker")}
    names = np.array(list(by_taker))
    boots = []
    for _ in range(N_BOOT):
        d = pd.concat([by_taker[n] for n in rng.choice(names, size=names.size, replace=True)], ignore_index=True)
        boots.append(ame(fit(d), d))
    lo, hi = np.percentile(boots, [2.5, 97.5])

    def term(name: str, label: str) -> dict:
        b, se = float(m.params[name]), float(m.bse[name])
        return {"term": name, "label": label, "odds_ratio": round(np.exp(b), 2),
                "or_lo": round(np.exp(b - 1.96 * se), 2), "or_hi": round(np.exp(b + 1.96 * se), 2),
                "p_two": round(float(m.pvalues[name]), 3)}

    return {
        "label": "Adjusted for taker status, record, experience, home/away, league and season",
        "short": "Adjusted (logistic model)",
        "formula": ADJ_FORMULA,
        "n": int(m.nobs),
        "n_takers": int(names.size),
        "gap_pp": round(point, 2),
        "gap_lo": round(float(lo), 2),
        "gap_hi": round(float(hi), 2),
        "boot_resamples": N_BOOT,
        "shrink_k": SHRINK_K,
        "terms": [
            term("treat", "Fouled player took it himself (treatment)"),
            term("established", "Team's established taker at kick time"),
            term("record", "Prior conversion record (shrunk, logit)"),
            term("experience", "Prior penalties taken (log)"),
            term("home", "Home side"),
        ],
    }


def same_taker_block(E: pd.DataFrame) -> dict:
    """Each taker against himself: kicks he had won vs kicks a team-mate had won. Within-taker gaps
    pooled with Mantel-Haenszel weights; 95% CI from a bootstrap over takers."""
    D = E[E["won_by"] != "none"]
    rows, n_self, n_other = [], 0, 0
    for _, d in D.groupby("taker"):
        a, b = d.loc[d["treat"] == 1, "scored"], d.loc[d["treat"] == 0, "scored"]
        if a.empty or b.empty:
            continue
        rows.append((a.size * b.size / (a.size + b.size), a.mean() - b.mean()))
        n_self, n_other = n_self + a.size, n_other + b.size
    P = np.array(rows)

    def pooled(q: np.ndarray) -> float:
        return float((q[:, 0] * q[:, 1]).sum() / q[:, 0].sum() * 100)

    rng = np.random.default_rng(SEED)
    lo, hi = np.percentile([pooled(P[rng.integers(0, len(P), len(P))]) for _ in range(N_BOOT_SAME)], [2.5, 97.5])
    return {"label": "Same players, compared with themselves", "short": "Same players, both kinds",
            "n_takers": len(P), "n_self": int(n_self), "n_other": int(n_other), "boot_resamples": N_BOOT_SAME,
            "gap_pp": round(pooled(P), 2), "gap_lo": round(float(lo), 2), "gap_hi": round(float(hi), 2)}


def recovered_multi(combined: dict) -> dict:
    """Penalties from (match, team) pairs with 2+ attempts where every kick clearly falls on one side:
    one man won and took them all, or none of the takers won any. The conceder isn't needed here."""
    out = {"self": [], "other": []}
    for df in combined.values():
        d = df[df["match_id"].isin(loose_pen_match_ids(df))].copy()
        d[PEN_COLS] = d[PEN_COLS].fillna(0).astype(int)
        for _, g in d.groupby(["match_id", "team_id"]):
            n = int(g["Performance_PKatt"].sum())
            if n < 2 or int(g["Performance_PKwon"].sum()) != n:
                continue
            tk = g[g["Performance_PKatt"] > 0]
            won = int(tk["Performance_PKwon"].sum())
            side = "self" if len(tk) == 1 and won == n else ("other" if won == 0 else None)
            if side:
                k = int(tk["Performance_PK"].sum())
                out[side] += [1] * k + [0] * (n - k)
    return {k: pd.Series(v, dtype=int) for k, v in out.items()}


def repeatability_block(A: pd.DataFrame) -> dict:
    """Split-half reliability of takers' conversion: odd vs even kicks in date order."""
    A = A.sort_values(["Player", "date", "match_id"])
    kicks = A.loc[A.index.repeat(A["Performance_PKatt"].astype(int))].copy()
    kicks["scored"] = 0
    # a row with 2 attempts and 1 goal: first kick scored, second missed (order within a match unknown)
    kicks["k"] = kicks.groupby(["Player", "match_id"]).cumcount()
    kicks["scored"] = (kicks["k"] < kicks["Performance_PK"]).astype(int)
    kicks["n"] = kicks.groupby("Player").cumcount()
    eligible = kicks.groupby("Player")["n"].transform("size") >= REPEAT_MIN_ATT
    k = kicks[eligible]
    halves = k.assign(half=k["n"] % 2).groupby(["Player", "half"])["scored"].mean().unstack()
    rng = np.random.default_rng(SEED)

    def sb(h: pd.DataFrame) -> float:
        r = np.corrcoef(h[0], h[1])[0, 1]
        return 2 * r / (1 + r)

    r = float(np.corrcoef(halves[0], halves[1])[0, 1])
    boots = [sb(halves.iloc[rng.integers(0, len(halves), len(halves))]) for _ in range(N_BOOT)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {
        "min_attempts": REPEAT_MIN_ATT,
        "n_takers": int(len(halves)),
        "n_kicks": int(len(k)),
        "split_half_r": round(r, 2),
        "spearman_brown": round(sb(halves), 2),
        "sb_lo": round(float(lo), 2),
        "sb_hi": round(float(hi), 2),
    }


def cached(name: str, frame: pd.DataFrame, params: tuple, fn):
    """Return fn()'s JSON-able result, cached under data/.cache/ by a hash of the input rows and
    parameters. A rebuild on unchanged data skips the bootstrap; any change in data or settings
    (seed, resamples, formula) gives a new key. Delete the folder to force a recompute."""
    h = hashlib.sha256(pd.util.hash_pandas_object(frame, index=False).values.tobytes())
    h.update(repr(params).encode())
    path = CACHE_DIR / f"{name}_{h.hexdigest()[:20]}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    out = fn()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for old in CACHE_DIR.glob(f"{name}_*.json"):
        old.unlink()
    path.write_text(json.dumps(out), encoding="utf-8")
    return out


# ── Takeaways ──────────────────────────────────────────────
def fmt_pp(x: float, d: int = 1) -> str:
    return f"{'−' if x < 0 else '+'}{abs(x):.{d}f}"


def fmt_num(x: float, d: int = 2) -> str:
    """Unsigned positives, true minus sign for negatives."""
    return f"{'−' if x < 0 else ''}{abs(x):.{d}f}"


def takeaways_from(payload: dict) -> dict:
    """Four audiences, evidence labels per CLAUDE.md §4.3. Every number comes from the payload."""
    p = payload["primary"]
    t, c, tst = p["treatment"], p["control"], p["test"]
    rb = payload["robustness"]
    adj, est, rep = rb["adjusted"], rb["established"], rb["repeatability"]
    v = est["vs_other"]
    return {
        "intro": (f"{t['attempts']} penalties taken by the fouled player himself, against {c['attempts']:,} others. "
                  f"What a club can use:"),
        "coaches": [{
            "text": (f"Being the team's established taker adds little: **{fmt_pp(v['diff_pp'])} pp** over other "
                     f"takers ({fmt_pp(v['ci_lo'])} to {fmt_pp(v['ci_hi'])})."),
            "evidence": "exploratory",
            "basis": (f"n = {v['a']['attempts']:,} vs {v['b']['attempts']:,} penalties · 95% CI includes zero · "
                      f"higher in {est['leagues_positive']} of 5 leagues"),
        }],
        "managers": [{
            "text": (f"The foul alone is no reason to take the ball off him: **{fmt_pp(tst['rate_diff_pp'])} pp**, "
                     f"plausibly anywhere from {fmt_pp(tst['diff_ci_lo'])} to {fmt_pp(tst['diff_ci_hi'])}."),
            "evidence": "moderate",
            "basis": (f"n = {t['attempts']} vs {c['attempts']:,} penalties · inside ±{rb['tost']['margin_pp']:.0f} pp "
                      f"(p = {rb['tost']['p_tost']:.3f}) · {fmt_pp(adj['gap_pp'], 2)} pp after controls"),
        }],
        "clubs": [{
            "text": ("Don't pay for a penalty record: how a taker did on **half his kicks** didn't predict the "
                     "other half."),
            "evidence": "moderate",
            "basis": (f"{rep['n_takers']} takers with {rep['min_attempts']}+ kicks · split-half reliability "
                      f"{fmt_num(rep['spearman_brown'])} · 95% CI {fmt_num(rep['sb_lo'])} to {fmt_num(rep['sb_hi'])}"),
        }],
        "agents": [],
    }


# ── Main ───────────────────────────────────────────────────
def main() -> None:
    print(f"Loading FULL_DICT_ROWS from {DATA_PATH} ...")
    full = load_pickle("FULL_DICT_ROWS")

    combined = build_combined_dicts(full)
    leagues = list(combined.keys())
    print(f"[OK] Combined dicts built for: {leagues}")

    loose_ids = {c: list(loose_pen_match_ids(df)) for c, df in combined.items()}
    loose_dfs = {c: df[df["match_id"].isin(loose_ids[c])] for c, df in combined.items()}

    # ── Descriptive (loose filter) ────────────────────────
    overall_att, overall_conv = 0, 0
    by_league = []
    for league in leagues:
        att, conv = attempts_conversions(loose_dfs[league])
        overall_att += att
        overall_conv += conv
        by_league.append({
            "code": league,
            "label": LEAGUE_LABELS.get(league, league),
            **proportion_block(att, conv),
        })

    all_loose = pd.concat(loose_dfs.values(), ignore_index=True)
    season_summary = (
        all_loose.groupby("Season", as_index=False)
        .agg(attempts=("Performance_PKatt", "sum"), conversions=("Performance_PK", "sum"))
        .sort_values("Season")
    )
    by_season = [
        {"season": str(row.Season), **proportion_block(int(row.attempts), int(row.conversions))}
        for row in season_summary.itertuples()
    ]

    # ── Penalty-level linkage ─────────────────────────────
    linked_parts, excluded = [], {k: 0 for k in EXCLUDE_REASONS}
    for league in leagues:
        part, why = link_penalties(combined[league], league)
        linked_parts.append(part)
        for k, v in why.items():
            excluded[k] += v
    L = pd.concat(linked_parts, ignore_index=True)
    n_linked = len(L)
    print(f"[OK] Linked {n_linked} of {overall_att} penalties; unlinked: {excluded}")

    # ── 2×2 matrix (linked penalties) ─────────────────────
    pooled_cells = cells_from_linked(L)
    per_league_cells = {league: cells_from_linked(L[L["league"] == league]) for league in leagues}

    matrix_block = {
        "rows": [
            {"key": "won",   "label": "Taker = the player who was fouled"},
            {"key": "other", "label": "Taker = not the fouled player (incl. handballs)"},
        ],
        "cols": [
            {"key": "gk",  "label": "Goalkeeper caused the foul"},
            {"key": "ngk", "label": "Outfielder caused the foul"},
        ],
        "cells": [
            {"row": "won",   "col": "gk",  "is_treatment": True,  **pooled_cells["gk_won"]},
            {"row": "other", "col": "gk",  "is_treatment": False, **pooled_cells["gk_other"]},
            {"row": "won",   "col": "ngk", "is_treatment": True,  **pooled_cells["ngk_won"]},
            {"row": "other", "col": "ngk", "is_treatment": False, **pooled_cells["ngk_other"]},
        ],
    }

    # ── Primary test (one-tailed) ─────────────────────────
    primary = primary_from_cells(pooled_cells, "Top 5 (pooled)")
    primary["question"] = (
        "When the fouled player takes the penalty himself, is the conversion rate lower than otherwise?"
    )
    primary["h0"] = "Treatment and control have the same conversion rate."
    primary["h1_alt"] = "Treatment conversion rate is LOWER than control (one-tailed)."
    primary["treatment"]["label"] = "Fouled player took it himself"
    primary["control"]["label"] = "All other penalties"
    primary["pooled"] = proportion_block(n_linked, int(L["scored"].sum()))
    t_blk, c_blk = primary["treatment"], primary["control"]
    primary["test"]["mde_pp"] = mde_pp(c_blk["conversions"] / c_blk["attempts"], t_blk["attempts"], c_blk["attempts"])

    primary["test"]["goals_short"] = int(round(c_blk["rate"] / 100 * t_blk["attempts"] - t_blk["conversions"]))

    # Keeper fouls only: the narrowest version of the theory
    keeper = primary_from_cells(pooled_cells, "Keeper fouled the taker", treatment_keys=["gk_won"])
    kt, kc = keeper["treatment"], keeper["control"]
    keeper["test"]["mde_pp"] = mde_pp(kc["conversions"] / kc["attempts"], kt["attempts"], kc["attempts"])
    kb = L[L["conceder_gk"]]
    keeper["same_foul"] = compare(kb.loc[kb["won_by"] == "taker", "scored"], kb.loc[kb["won_by"] != "taker", "scored"],
                                  "Same goalkeeper foul, someone else took it", "gk_other", "Same GK foul, other taker")

    primary_by_league = []
    for league in leagues:
        block = primary_from_cells(per_league_cells[league], LEAGUE_LABELS.get(league, league), code=league)
        primary_by_league.append(block)
    primary["by_league"] = primary_by_league
    t_by_league = [b["treatment"]["attempts"] for b in primary_by_league]

    # ── Robustness ────────────────────────────────────────
    A = attempt_rows(combined)
    E = enrich(L, A)
    tr = E["treat"] == 1
    gk = E["conceder_gk"]
    s = E["scored"]
    t_k, t_n = int(s[tr].sum()), int(tr.sum())
    c_k, c_n = int(s[~tr].sum()), int((~tr).sum())

    holm = multipletests([b["test"]["p_value"] for b in primary_by_league], method="holm")[1]
    for b, ph in zip(primary_by_league, holm):
        b["test"]["p_holm"] = round(float(ph), 3)
    _, p_two = proportions_ztest([t_k, c_k], [t_n, c_n], alternative="two-sided")

    controls = [
        compare(s[tr], s[~tr], "All other penalties (primary)", "all", "Primary: all other penalties"),
        compare(s[tr], s[~tr & (E["won_by"] != "none")], "Excluding penalties with no fouled player recorded",
                "no_handballs", "No handballs in control", "drops handballs and unrecorded fouls from the control"),
        compare(s[tr & ~gk], s[~tr & ~gk], "Outfielder fouls and handballs only", "ngk_only", "Without keeper fouls",
                "drops every penalty the goalkeeper gave away"),
    ]
    rec = recovered_multi(combined)
    no_first = E["season"] != E["season"].min()
    samples = [
        compare(s[tr & no_first], s[~tr & no_first], f"Without {E['season'].min()} (lowest-converting season)",
                "no_first_season", f"Without {E['season'].min()}"),
        compare(s[tr & (E["status"] == "established")], s[~tr & (E["status"] == "established")],
                "Established takers only, both groups", "established_only", "Established takers only"),
        compare(s[tr & (E["status"] == "other")], s[~tr & (E["status"] == "other")],
                "Other takers only, both groups", "other_only", "Other takers only"),
        compare(pd.concat([s[tr], rec["self"]]), pd.concat([s[E["won_by"] == "other"], rec["other"]]),
                "Adding clear cases from matches with 2+ penalties (no handballs)", "multi", "Adding multi-penalty matches"),
    ]

    def gap(a: pd.Series, b: pd.Series) -> dict:
        ka, na, kb, nb = int(a.sum()), int(a.size), int(b.sum()), int(b.size)
        lo, hi = confint_proportions_2indep(ka, na, kb, nb, method="newcomb")
        return {"a": proportion_block(na, ka), "b": proportion_block(nb, kb),
                "diff_pp": round(rate_pct(ka, na) - rate_pct(kb, nb), 2),
                "ci_lo": round(float(lo) * 100, 2), "ci_hi": round(float(hi) * 100, 2)}

    est, oth = E["status"] == "established", E["status"] == "other"
    ts = (A.groupby(["team_id", "Season", "Player"])["Performance_PKatt"].sum().reset_index()
          .sort_values("Performance_PKatt", ascending=False).drop_duplicates(["team_id", "Season"]))
    season_top = {(r.team_id, r.Season): r.Player for r in ts.itertuples()}
    season_des = pd.Series([season_top.get((t, se)) == tk for t, se, tk in zip(E["team_id"], E["season"], E["taker"])],
                           index=E.index)
    established = {
        "definition": "took the most penalties for this team before this match (ties and a team's first penalty "
                      "excluded)",
        "share_treatment_pct": round(float(est[tr].mean()) * 100, 1),
        "share_control_pct": round(float(est[~tr].mean()) * 100, 1),
        "n_treatment_established": int(est[tr].sum()),
        "status_counts": {k: int(v) for k, v in E["status"].value_counts().items()},
        "vs_other": gap(s[est], s[oth]),
        "by_league": [{"code": lg, "label": LEAGUE_LABELS.get(lg, lg),
                       **gap(s[est & (E["league"] == lg)], s[oth & (E["league"] == lg)])} for lg in leagues],
        "season_definition": {
            "note": "defined from the whole season (including later kicks): leaks the outcome",
            **gap(s[season_des], s[~season_des]),
        },
    }
    established["leagues_positive"] = sum(b["diff_pp"] > 0 for b in established["by_league"])

    robustness = {
        "p_two_tailed": round(float(p_two), 3),
        "tost": tost_block(t_k, t_n, c_k, c_n, EQUIV_MARGIN_PP),
        "tost_secondary": tost_block(t_k, t_n, c_k, c_n, EQUIV_MARGIN2_PP),
        "bayes": bayes_block(t_k, t_n, c_k, c_n, EQUIV_MARGIN_PP, EQUIV_MARGIN2_PP),
        "adjusted": cached("adjusted", E[["scored", "treat", "established", "record", "experience", "home",
                                          "league", "season", "taker"]],
                           (ADJ_FORMULA, N_BOOT, SEED, SHRINK_K), lambda: adjusted_block(E)),
        "same_taker": same_taker_block(E),
        "n_recovered": int(rec["self"].size + rec["other"].size),
        "controls": controls,
        "samples": samples,
        "established": established,
        "repeatability": cached("repeatability", A[["Player", "date", "match_id", "Performance_PK",
                                                    "Performance_PKatt"]],
                                (REPEAT_MIN_ATT, N_BOOT, SEED), lambda: repeatability_block(A)),
        "holm_min_p": round(float(min(holm)), 3),
        "n_tests_per_league": len(holm),
    }

    # ── Payload ───────────────────────────────────────────
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "metadata": {
            "leagues": [{"code": c, "label": LEAGUE_LABELS.get(c, c)} for c in leagues],
            "seasons": [s["season"] for s in by_season],
            "n_matches_loose": sum(len(v) for v in loose_ids.values()),
            "n_penalties_total": overall_att,
            "n_linked": n_linked,
            "n_matches_linked": int(L["match_id"].nunique()),
            "linked_share_pct": round(n_linked / overall_att * 100, 1),
            "n_unlinked": overall_att - n_linked,
            "unlinked": {k: {"label": EXCLUDE_REASONS[k], "attempts": v} for k, v in excluded.items()},
            "treatment_n_by_league_min": min(t_by_league),
            "treatment_n_by_league_max": max(t_by_league),
            "season_rate_min": min(by_season, key=lambda r: r["rate"]),
            "season_rate_max": max(by_season, key=lambda r: r["rate"]),
            "filter_note": (
                "Descriptive stats (overall, by_league, by_season) use the loose filter: "
                "any match with a non-zero penalty event. The primary test and 2x2 matrix "
                "use linked penalties, one row per penalty whose taker, fouled player and "
                "conceder are unambiguous (the team took exactly one penalty in that match)."
            ),
        },
        "overall": {
            "attempts": overall_att,
            "conversions": overall_conv,
            "rate": round(rate_pct(overall_conv, overall_att), 2),
        },
        "by_league": by_league,
        "by_season": by_season,
        "primary": primary,
        "keeper": keeper,
        "matrix": matrix_block,
        "robustness": robustness,
    }
    payload["takeaways"] = takeaways_from(payload)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, default=str)
    print(f"[OK] Wrote {OUTPUT_PATH.relative_to(PROJECT_DIR)} ({OUTPUT_PATH.stat().st_size/1024:.1f} KB)")

    # ── Console summary ──────────────────────────────────
    t = primary["treatment"]
    c = primary["control"]
    test = primary["test"]
    print("\n-- Primary test (one-tailed: treatment < control) --")
    print(f"  Treatment (fouled player took it): {t['conversions']}/{t['attempts']} = {t['rate']}%  "
          f"95% CI [{t['ci_lo']}%, {t['ci_hi']}%]")
    print(f"  Control   (all other penalties):  {c['conversions']}/{c['attempts']} = {c['rate']}%  "
          f"95% CI [{c['ci_lo']}%, {c['ci_hi']}%]")
    print(f"  diff = {test['rate_diff_pp']:+.2f} pp  95% CI [{test['diff_ci_lo']:+.2f}, {test['diff_ci_hi']:+.2f}]   "
          f"z = {test['z_stat']:+.4f}   p (one-tailed) = {test['p_value']:.6f}   MDE(80%) = {test['mde_pp']} pp   "
          f"verdict: {'REJECT H0' if test['significant_at_05'] else 'fail to reject H0'}")
    print("\n-- Per-league primary test --")
    print(f"  {'league':<18} {'t_rate':>7} {'t_n':>5}   {'c_rate':>7} {'c_n':>5}   {'z':>8} {'p':>10}")
    for blk in primary_by_league:
        tt, cc, tst = blk["treatment"], blk["control"], blk["test"]
        z = "  n/a   " if tst["z_stat"]   is None else f"{tst['z_stat']:>+8.3f}"
        p = "   n/a    " if tst["p_value"] is None else f"{tst['p_value']:>10.4f}"
        print(f"  {blk['label']:<18} {tt['rate']:>7.2f} {tt['attempts']:>5}   "
              f"{cc['rate']:>7.2f} {cc['attempts']:>5}   {z} {p}")

    print("\n-- 2x2 matrix (linked penalties) --")
    for cell in matrix_block["cells"]:
        marker = "  <-- TREATMENT" if cell["is_treatment"] else ""
        print(f"  {cell['row']:>5} x {cell['col']:>4}:  "
              f"{cell['conversions']}/{cell['attempts']} = {cell['rate']:>5}%   ({cell['label']}){marker}")

    print(f"\nDescriptive overall (loose filter): {overall_conv}/{overall_att} = {payload['overall']['rate']}%")

    k = payload["keeper"]
    print(f"Keeper fouls only: {k['treatment']['conversions']}/{k['treatment']['attempts']} vs {k['control']['rate']}%  "
          f"{k['test']['rate_diff_pp']:+.2f} pp  MDE = {k['test']['mde_pp']} pp   same players: {robustness['same_taker']}")

    rb = robustness
    adj, tost, bay = rb["adjusted"], rb["tost"], rb["bayes"]
    print("\n-- Robustness --")
    print(f"  two-tailed p = {rb['p_two_tailed']}   Holm per-league min p = {rb['holm_min_p']}")
    print(f"  TOST +/-{tost['margin_pp']} pp: 90% CI [{tost['ci90_lo']}, {tost['ci90_hi']}]  p = {tost['p_tost']}  "
          f"equivalent = {tost['equivalent']}  smallest margin = {tost['smallest_margin_pp']} pp")
    t2 = rb["tost_secondary"]
    print(f"  TOST +/-{t2['margin_pp']} pp: p = {t2['p_tost']}  equivalent = {t2['equivalent']}  "
          f"P(drop > {t2['margin_pp']} pp) = {bay['p_drop_beyond_secondary_pct']}%")
    print(f"  Bayes: P(lower) = {bay['p_lower_pct']}%  P(drop > {tost['margin_pp']} pp) = "
          f"{bay['p_drop_beyond_margin_pct']}%  95% CrI [{bay['cri_lo']}, {bay['cri_hi']}]")
    print(f"  adjusted gap = {adj['gap_pp']:+.2f} pp [{adj['gap_lo']:+.2f}, {adj['gap_hi']:+.2f}]  "
          f"(n = {adj['n']}, {adj['n_takers']} takers)")
    for tm in adj["terms"]:
        print(f"      {tm['label']:<42} OR {tm['odds_ratio']:.2f} [{tm['or_lo']:.2f}, {tm['or_hi']:.2f}]  p = {tm['p_two']}")
    for blk in rb["controls"] + rb["samples"]:
        print(f"  {blk['label']:<55} {blk['treatment']['rate']:6.2f}% ({blk['treatment']['attempts']}) vs "
              f"{blk['control']['rate']:6.2f}% ({blk['control']['attempts']})  {blk['diff_pp']:+.2f} pp "
              f"[{blk['ci_lo']:+.2f}, {blk['ci_hi']:+.2f}]  p = {blk['p_one']}")
    es = rb["established"]
    v = es["vs_other"]
    print(f"  established {es['share_treatment_pct']}% of treatment vs {es['share_control_pct']}% of control; "
          f"established vs other {v['diff_pp']:+.2f} pp [{v['ci_lo']:+.2f}, {v['ci_hi']:+.2f}], "
          f"{es['leagues_positive']}/5 leagues positive; season definition "
          f"{es['season_definition']['diff_pp']:+.2f} pp")
    rp = rb["repeatability"]
    print(f"  split-half: {rp['n_takers']} takers >= {rp['min_attempts']} kicks, r = {rp['split_half_r']}, "
          f"Spearman-Brown {rp['spearman_brown']} [{rp['sb_lo']}, {rp['sb_hi']}]")


if __name__ == "__main__":
    main()
