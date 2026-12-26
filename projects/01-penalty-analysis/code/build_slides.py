"""
build_slides.py — Renball Project 01 slide builder
===================================================

Generates an 18-slide 16:9 deck for the penalty conversion project. All
numbers are pulled from ../data/data.json so the deck stays in sync
with the build.

Styling and slide layouts come exclusively from
`assets/slides/renball_slide_master.py` — never reimplement them here.

Run:
    python code/build_slides.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# ── Pull in the shared Renball slide master ─────────────────
SCRIPT_DIR  = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
REPO_ROOT   = PROJECT_DIR.parent.parent
SHARED      = REPO_ROOT / "assets" / "slides"
sys.path.insert(0, str(SHARED))

import renball_slide_master as R  # noqa: E402
import renball_chart_style as CS     # noqa: E402  (on sys.path via the slide master)
from pptx.enum.text import PP_ALIGN  # noqa: E402
from pptx.util import Pt           # noqa: E402

DATA_JSON   = PROJECT_DIR / "data" / "data.json"
OUTPUT_PPTX = PROJECT_DIR / "slides.pptx"


def sgn(x: float, d: int = 1) -> str:
    """Signed number with a true minus sign."""
    return f"{'−' if x < 0 else '+'}{abs(x):.{d}f}"


def num(x: float, d: int = 2) -> str:
    """Unsigned positives, true minus sign for negatives."""
    return f"{'−' if x < 0 else ''}{abs(x):.{d}f}"


def dot_interval(ax, labels, vals, los, his, ns, *, colors=None, label_fmt="{:.1f}%"):
    """A dot at each rate with a line for its 95% interval on a nice_range axis (no truncated bars)."""
    xs = range(len(vals))
    colors = colors or [R.MPL_ACCENT] * len(vals)
    for x, v, lo, hi, col in zip(xs, vals, los, his, colors):
        ax.plot([x, x], [lo, hi], color=col, linewidth=3, solid_capstyle="butt", alpha=0.85)
        ax.plot([x], [v], "o", color=R.MPL_TEXT, markersize=8, zorder=3)
        ax.text(x + 0.08, v, label_fmt.format(v), va="center", color=R.MPL_TEXT, fontsize=10)
    lo, hi = CS.nice_range(list(los) + list(his), padding=2)
    ax.set_ylim(lo, hi)
    ax.set_xticks(list(xs))
    ax.set_xticklabels([f"{lab}\nn = {n:,}" for lab, n in zip(labels, ns)], fontsize=9)
    ax.set_xlim(-0.6, len(vals) - 0.4)
    ax.set_ylabel("Conversion rate (%)", color=R.MPL_TEXT_SEC, fontsize=11)


# ════════════════════════════════════════════════════════════════════════
# Slide content
# ════════════════════════════════════════════════════════════════════════
def slide_title(prs, d):
    date_str = "October 2026"
    R.add_title_slide(
        prs,
        title="Should the Fouled Player Take the Penalty *Himself*?",
        subtitle="A ONE-TAILED Z-TEST · TOP 5 EUROPEAN LEAGUES",
        date=date_str,
        project_num="01",
    )


def slide_tldr(prs, d):
    t = d["primary"]["treatment"]
    c = d["primary"]["control"]
    tst = d["primary"]["test"]

    s = R.add_blank_slide(prs)
    R.add_section_header(s, "TL;DR", "Three *sentences*")

    rows = [
        ("THE QUESTION",
         "When the fouled player takes the penalty himself, does he score less often?"),
        ("THE TEST",
         f"One-tailed two-proportion z-test. Treatment n = {t['attempts']} "
         f"({t['rate']}%). Control n = {c['attempts']:,} ({c['rate']}%)."),
        ("THE RESULT",
         f"No visible difference: Δ = {sgn(tst['rate_diff_pp'], 2)} pp (95% CI {sgn(tst['diff_ci_lo'])} to "
         f"{sgn(tst['diff_ci_hi'])}). Every check agrees ({sgn(d['robustness']['adjusted']['gap_pp'], 2)} pp after "
         "controls). The foul alone is no reason to take the ball off him."),
    ]
    y = R.BODY_TOP
    for label, body in rows:
        R.add_mono_label(s, R.BODY_LEFT, y, 2.4, 0.3, label,
                         color=R.ACCENT, size=10)
        R.add_text(s, R.BODY_LEFT + 2.5, y - 0.07, 9.3, 1.2, body,
                   font=R.SERIF, size=20, color=R.TEXT)
        y += 1.55


def slide_theory(prs, d):
    s = R.add_blank_slide(prs)
    R.add_section_header(s, "THE THEORY", "Why we'd *expect* a drop")
    R.add_text(s, R.BODY_LEFT, R.BODY_TOP, R.BODY_MAX_W, 0.7,
               "The fouled player walks straight to the spot.",
               font=R.SERIF, size=24, color=R.TEXT, italic=True)
    R.add_text(s, R.BODY_LEFT, R.BODY_TOP + 1.0, 6.0, 3.4,
               "Theory of the taker: physically jarred (body contact, hit the ground, "
               "adrenaline). Emotionally agitated, narrowed focus.",
               font=R.SANS, size=15, color=R.TEXT_SECONDARY)
    R.add_text(s, R.BODY_LEFT + 6.3, R.BODY_TOP + 1.0, 5.7, 3.4,
               "Theory of the keeper: if he made the foul himself, he has something to put right. "
               "Tested separately, because it covers far fewer kicks.",
               font=R.SANS, size=15, color=R.TEXT_SECONDARY)
    R.add_text(s, R.BODY_LEFT, R.CAPTION_TOP, R.BODY_MAX_W, 0.3,
               "→ If the foul pulls conversion down, the bench should hand the ball to someone else.",
               font=R.SANS, size=13, color=R.ACCENT, italic=True)


def slide_data(prs, d):
    s = R.add_blank_slide(prs)
    R.add_section_header(s, "DATA", "What we built the test on")

    seasons = d["metadata"]["seasons"]
    seasons_label = f"{seasons[0]} → {seasons[-1]}" if seasons else "n/a"
    t_n = d["primary"]["treatment"]["attempts"]

    stats = [
        (f"{d['overall']['attempts']:,}",            "PENALTIES (LOOSE FILTER)"),
        (f"{d['metadata']['n_linked']:,}",           "LINKED PENALTIES"),
        (f"{t_n:,}",                                  "TAKEN BY THE FOULED MAN"),
        (str(len(d["metadata"]["leagues"])),         "LEAGUES"),
    ]
    x = R.BODY_LEFT
    for value, label in stats:
        R.add_rect(s, x, R.BODY_TOP, 2.85, 1.6, R.BG_CARD,
                   border=R.BORDER, border_pt=0.75)
        R.add_text(s, x + 0.2, R.BODY_TOP + 0.15, 2.6, 0.9, value,
                   font=R.SERIF, size=42, color=R.ACCENT)
        R.add_mono_label(s, x + 0.2, R.BODY_TOP + 1.05, 2.6, 0.3, label,
                         color=R.TEXT_MUTED, size=9)
        x += 3.0

    y = R.BODY_TOP + 1.95   # 3.55
    R.add_text(s, R.BODY_LEFT, y, R.BODY_MAX_W, 0.4,
               f"Seasons in scope: {seasons_label}",
               font=R.SANS, size=13, color=R.TEXT_SECONDARY)
    R.add_text(s, R.BODY_LEFT, y + 0.5, R.BODY_MAX_W, 0.4,
               "Competitions: Premier League, La Liga, Serie A, Bundesliga, Ligue 1.",
               font=R.SANS, size=13, color=R.TEXT_SECONDARY)
    R.add_text(s, R.BODY_LEFT, y + 1.0, R.BODY_MAX_W, 0.4,
               "Source: FBref player-match data, consolidated locally as FULL_DICT_ROWS.pkl.",
               font=R.SANS, size=13, color=R.TEXT_SECONDARY)
    R.add_text(s, R.BODY_LEFT, R.CAPTION_TOP, R.BODY_MAX_W, 0.3,
               "Linked = the team took exactly one penalty in the match, so taker, "
               "fouled player and conceder are unambiguous.",
               font=R.MONO, size=10, color=R.TEXT_MUTED)


def slide_method(prs, d):
    R.add_two_column_slide(
        prs,
        title="One-tailed two-proportion z-test",
        left={
            "label": "TREATMENT",
            "title": "Fouled player took it",
            "body": "Penalties where the player who was fouled took the kick himself, "
                    "whoever made the foul.",
            "accent": True,
        },
        right={
            "label": "CONTROL",
            "title": "All other penalties",
            "body": "Every other linked penalty: a team-mate took it, or no fouled player "
                    "was recorded (e.g. handball).",
        },
        eyebrow="METHOD",
        caption="H₀: conversion_treatment = conversion_control   ·   "
                "H₁: conversion_treatment < conversion_control (one-tailed, α = 0.05)   ·   "
                "95% Wilson CIs · statsmodels.proportions_ztest",
    )


def slide_by_league(prs, d):
    leagues = d["by_league"]
    labels = [l["label"] for l in leagues]
    rates = [l["rate"] for l in leagues]
    n_vals = [l["attempts"] for l in leagues]

    fig, ax = R.new_chart(width=11, height=4.3)
    dot_interval(ax, labels, rates, [l["ci_lo"] for l in leagues], [l["ci_hi"] for l in leagues], n_vals)

    R.add_chart_slide(prs,
                      "Conversion rate by league",
                      fig,
                      caption="Across the top 5 leagues conversion clusters tightly in the high 70s: league of "
                              "origin is not a major source of variation. Dots: rate; lines: 95% Wilson intervals.",
                      eyebrow="CONTEXT")


def slide_by_season(prs, d):
    seasons = d["by_season"]
    labels = [s["season"] for s in seasons]
    rates = [s["rate"] for s in seasons]
    n_vals = [s["attempts"] for s in seasons]

    fig, ax = R.new_chart(width=11, height=4.3)
    dot_interval(ax, labels, rates, [s["ci_lo"] for s in seasons], [s["ci_hi"] for s in seasons], n_vals)

    md = d["metadata"]
    s_lo, s_hi = md["season_rate_min"], md["season_rate_max"]
    R.add_chart_slide(prs,
                      "Conversion across seasons",
                      fig,
                      caption=f"Season rates run from {s_lo['rate']:.2f}% ({s_lo['season']}) to "
                              f"{s_hi['rate']:.2f}% ({s_hi['season']}); the lowest is dropped in a sensitivity check.",
                      eyebrow="CONTEXT")


def slide_primary(prs, d):
    """Bespoke layout: split chart on the left + result card on the right."""
    t = d["primary"]["treatment"]
    c = d["primary"]["control"]
    tst = d["primary"]["test"]

    s = R.add_blank_slide(prs)
    R.add_section_header(s, "PRIMARY TEST · ONE-TAILED",
                         "The gap is *under half a point*")

    body_top = R.BODY_TOP
    card_h = R.CAPTION_TOP - R.CAPTION_GAP - body_top   # 4.75"

    # Left chart: explicit (w, h) so we control placement precisely
    chart_w = 7.4
    chart_h = card_h
    fig, ax = R.new_chart(width=chart_w, height=chart_h)
    dot_interval(ax, ["Fouled player\ntook it himself", "All other\npenalties"],
                 [t["rate"], c["rate"]], [t["ci_lo"], c["ci_lo"]], [t["ci_hi"], c["ci_hi"]],
                 [t["attempts"], c["attempts"]], colors=[R.MPL_ACCENT, R.MPL_SECONDARY], label_fmt="{:.2f}%")
    R.add_chart_picture(s, fig, R.BODY_LEFT, body_top, chart_w, chart_h)

    # Right card
    x0 = R.BODY_LEFT + chart_w + 0.3   # 8.4
    card_w = R.BODY_MAX_W - chart_w - 0.3   # 4.3"
    R.add_rect(s, x0, body_top, card_w, card_h, R.BG_CARD,
               border=R.ACCENT, border_pt=1.5)

    R.add_mono_label(s, x0 + 0.25, body_top + 0.2, card_w - 0.5, 0.3,
                     "TREATMENT", color=R.TEXT_MUTED, size=9)
    R.add_text(s, x0 + 0.25, body_top + 0.5, card_w - 0.5, 0.7,
               f"{t['rate']:.2f}%",
               font=R.SERIF, size=28, color=R.ACCENT)
    R.add_text(s, x0 + 0.25, body_top + 1.15, card_w - 0.5, 0.3,
               f"n = {t['attempts']:,}  ·  95% CI [{t['ci_lo']:.2f}%, {t['ci_hi']:.2f}%]",
               font=R.MONO, size=9, color=R.TEXT_SECONDARY)

    R.add_mono_label(s, x0 + 0.25, body_top + 1.65, card_w - 0.5, 0.3,
                     "CONTROL", color=R.TEXT_MUTED, size=9)
    R.add_text(s, x0 + 0.25, body_top + 1.95, card_w - 0.5, 0.7,
               f"{c['rate']:.2f}%",
               font=R.SERIF, size=28, color=R.ACCENT)
    R.add_text(s, x0 + 0.25, body_top + 2.6, card_w - 0.5, 0.3,
               f"n = {c['attempts']:,}  ·  95% CI [{c['ci_lo']:.2f}%, {c['ci_hi']:.2f}%]",
               font=R.MONO, size=9, color=R.TEXT_SECONDARY)

    R.add_hline(s, x0 + 0.25, body_top + 3.15, card_w - 0.5,
                color=R.BORDER_LIGHT, pt=1)

    R.add_text(s, x0 + 0.25, body_top + 3.30, card_w - 0.5, 0.45,
               f"Δ = {tst['rate_diff_pp']:+.2f} pp   z = {tst['z_stat']:+.3f}",
               font=R.MONO, size=11, color=R.TEXT)
    verdict = "Reject H₀" if tst["significant_at_05"] else "Fail to reject H₀"
    R.add_text(s, x0 + 0.25, body_top + 3.75, card_w - 0.5, 0.4,
               f"p = {tst['p_value']:.4f} (one-tailed)  ·  {verdict}",
               font=R.MONO, size=11, color=R.ACCENT)

    R.add_text(s, R.BODY_LEFT, R.CAPTION_TOP, R.BODY_MAX_W, 0.3,
               f"Lines: 95% Wilson intervals. Difference 95% CI {tst['diff_ci_lo']:+.1f} to "
               f"{tst['diff_ci_hi']:+.1f} pp; smallest detectable drop ≈ {tst['mde_pp']:.1f} pp (80% power).",
               font=R.MONO, size=10, color=R.TEXT_MUTED)


def slide_robustness(prs, d):
    """Forest plot: every check's gap with its 95% interval."""
    rb = d["robustness"]
    adj, margin = rb["adjusted"], rb["tost"]["margin_pp"]
    rows = [(r["short"], r["diff_pp"], r["ci_lo"], r["ci_hi"]) for r in rb["controls"]]
    rows.append((adj["short"], adj["gap_pp"], adj["gap_lo"], adj["gap_hi"]))
    same = rb["same_taker"]
    rows.append((same["short"], same["gap_pp"], same["gap_lo"], same["gap_hi"]))
    rows += [(r["short"], r["diff_pp"], r["ci_lo"], r["ci_hi"]) for r in rb["samples"]]
    rows = rows[::-1]                                   # primary on top

    fig, ax = R.new_chart(width=11, height=4.5)
    ys = list(range(len(rows)))
    ax.axvspan(-margin, margin, color=R.MPL_ACCENT, alpha=0.07, linewidth=0)
    ax.axvline(0, color=R.MPL_TEXT_MUTED, linestyle=(0, (4, 4)), linewidth=1)
    for y, (label, dd, lo, hi) in zip(ys, rows):
        top = y == len(rows) - 1
        ax.plot([lo, hi], [y, y], color=R.MPL_ACCENT if top else R.MPL_TEXT_SEC, linewidth=3 if top else 2,
                solid_capstyle="butt")
        ax.plot([dd], [y], "o", color=R.MPL_ACCENT if top else R.MPL_TEXT, markersize=7)
        ax.text(hi + 0.6, y, f"{sgn(dd, 2)}  [{sgn(lo)}, {sgn(hi)}]", va="center",
                color=R.MPL_TEXT_SEC, fontsize=9)
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows], fontsize=10)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=R.MPL_BORDER, alpha=0.7, linewidth=0.6)
    lo = min(r[2] for r in rows) - 2
    hi = max(r[3] for r in rows) + 7
    ax.set_xlim(lo, hi)
    ax.set_xlabel("Gap in conversion, fouled taker minus comparison (pp)", color=R.MPL_TEXT_SEC, fontsize=10)

    R.add_chart_slide(prs, "Does it *hold up*?", fig,
                      caption=f"Bars: 95% intervals (adjusted, same players: bootstrap over takers). Shaded: ±{margin:.0f} pp "
                              "= no practical difference. Every check includes zero.",
                      eyebrow="ROBUSTNESS")


def slide_null(prs, d):
    """Three ways to bound the null."""
    tst = d["primary"]["test"]
    tost, bay = d["robustness"]["tost"], d["robustness"]["bayes"]
    s = R.add_blank_slide(prs)
    R.add_section_header(s, "BOUNDING THE NULL", "How big could the effect *still be*?")

    cards = [
        (f"{tst['mde_pp']:.1f} pp", "SMALLEST DROP WE'D RELIABLY DETECT",
         f"80% power, one-tailed 5% test. The observed gap is {sgn(tst['rate_diff_pp'], 2)} pp: {tst['goals_short']} more goals would have closed it."),
        (f"{tost['smallest_margin_pp']:.1f} pp", "A DROP BIGGER THAN THIS IS UNLIKELY",
         f"The 90% CI ({sgn(tost['ci90_lo'])} to {sgn(tost['ci90_hi'])}) sits inside ±{tost['margin_pp']:.0f} pp, "
         f"our line for no practical difference (equivalence p = {tost['p_tost']:.3f}). Margin set after the analysis."),
        (f"{bay['p_lower_pct']:.1f}%", "CHANCE THE FOULED TAKER CONVERTS LESS",
         f"Bayesian, flat priors. {bay['p_drop_beyond_margin_pct']:.1f}% chance the drop exceeds "
         f"{tost['margin_pp']:.0f} pp; 95% credible interval {sgn(bay['cri_lo'])} to {sgn(bay['cri_hi'])} pp."),
    ]
    gap = 0.25
    w = (R.BODY_MAX_W - 2 * gap) / 3
    h = R.CAPTION_TOP - R.CAPTION_GAP - R.BODY_TOP
    for i, (value, label, body) in enumerate(cards):
        x = R.BODY_LEFT + i * (w + gap)
        R.add_rect(s, x, R.BODY_TOP, w, h, R.BG_CARD, border=R.BORDER_LIGHT, border_pt=0.75)
        R.add_text(s, x + 0.25, R.BODY_TOP + 0.25, w - 0.5, 1.0, value,
                   font=R.SERIF, size=44, color=R.ACCENT)
        R.add_mono_label(s, x + 0.25, R.BODY_TOP + 1.35, w - 0.5, 0.6, label,
                         color=R.TEXT_MUTED, size=9)
        R.add_text(s, x + 0.25, R.BODY_TOP + 2.0, w - 0.5, h - 2.2, body,
                   font=R.SANS, size=14, color=R.TEXT_SECONDARY)
    R.add_text(s, R.BODY_LEFT, R.CAPTION_TOP, R.BODY_MAX_W, 0.3,
               "A big drop is unlikely. A small one could still hide in there.",
               font=R.MONO, size=10, color=R.TEXT_MUTED)


def slide_keeper(prs, d):
    """Keeper fouls only: the open question."""
    k = d["keeper"]
    t, c, sf, tst = k["treatment"], d["primary"]["control"], k["same_foul"]["control"], k["test"]
    fig, ax = R.new_chart(width=11, height=4.3)
    dot_interval(ax, ["Keeper fouled him,\ntook it himself", "Same foul,\nother taker", "All penalties not taken\nby the fouled player"],
                 [t["rate"], sf["rate"], c["rate"]], [t["ci_lo"], sf["ci_lo"], c["ci_lo"]],
                 [t["ci_hi"], sf["ci_hi"], c["ci_hi"]], [t["attempts"], sf["attempts"], c["attempts"]],
                 colors=[R.MPL_ACCENT, R.MPL_TEXT_SEC, R.MPL_SECONDARY], label_fmt="{:.2f}%")
    R.add_chart_slide(prs, "When the *keeper* made the foul", fig,
                      caption=f"{sgn(tst['rate_diff_pp'], 2)} pp, but anywhere from {sgn(tst['diff_ci_lo'])} to "
                              f"{sgn(tst['diff_ci_hi'])} pp. Too few kicks to call: only a drop of about "
                              f"{tst['mde_pp']:.1f} pp would reliably show.",
                      eyebrow="THE OPEN QUESTION")


def slide_taker(prs, d):
    est, rep = d["robustness"]["established"], d["robustness"]["repeatability"]
    v, sd = est["vs_other"], est["season_definition"]
    R.add_two_column_slide(
        prs,
        title="Does *who takes it* matter?",
        left={
            "label": "THE ESTABLISHED TAKER",
            "title": f"{sgn(v['diff_pp'], 2)} pp",
            "body": (f"Edge of the team's established taker (most penalties for the club before the match) over "
                     f"other takers: 95% CI {sgn(v['ci_lo'])} to {sgn(v['ci_hi'])}. He took "
                     f"{est['share_treatment_pct']:.1f}% of treatment kicks vs {est['share_control_pct']:.1f}% of the rest."),
            "accent": True,
        },
        right={
            "label": "THE TAKER'S RECORD",
            "title": f"{num(rep['spearman_brown'])} reliability",
            "body": (f"Split-half, {rep['n_takers']} takers with {rep['min_attempts']}+ kicks (95% CI "
                     f"{num(rep['sb_lo'])} to {num(rep['sb_hi'])}). A taker's hit rate on alternate kicks says "
                     "nothing useful about the rest: penalty records behave like noise at these sample sizes."),
        },
        eyebrow="THE TAKER",
        caption=(f"Define the taker from the whole season instead and the edge jumps to {sgn(sd['diff_pp'], 2)} pp, "
                 "largely the outcome leaking in: takers who miss lose the job."),
    )


def slide_takeaways(prs, d):
    R.add_takeaways_slide(prs, d["takeaways"], show_basis=True)


def slide_limitations(prs, d):
    tst, md = d["primary"]["test"], d["metadata"]
    R.add_bullet_slide(
        prs,
        "What this *can't* tell you",
        bullets=[
            "Taking it is a choice: a shaken player may have handed the ball over, so this is no reason to push it on him.",
            f"Small effects can hide: a real drop below ~{tst['mde_pp']:.1f} pp would often go unseen "
            f"(~{d['keeper']['test']['mde_pp']:.1f} pp for keeper fouls alone).",
            "\"Fouled\" is not \"hurt\": the data record who won the penalty, not whether he was injured.",
            "No minute, scoreline or goalkeeper in the model: the player-match table has neither.",
            f"{md['n_unlinked']} of {md['n_penalties_total']:,} penalties can't be linked (mostly a team taking 2+ in a match).",
        ],
        eyebrow="LIMITATIONS",
    )


def slide_matrix(prs, d):
    """Bespoke 2×2 matrix layout."""
    s = R.add_blank_slide(prs)
    R.add_section_header(s, "2×2 CONTEXT", "The *four* situations")

    m = d["matrix"]
    by_rc = {(cc["row"], cc["col"]): cc for cc in m["cells"]}

    # Grid: 1 header row + 2 data rows. Total grid height fits within body zone.
    # header 0.7 + 2 × 1.85 = 4.4". Body has 5.2" available before caption.
    label_w = 2.5
    cell_w = 4.0
    cell_h = 1.85
    grid_w = label_w + 2 * cell_w   # 10.5"
    grid_x = R.BODY_LEFT + (R.BODY_MAX_W - grid_w) / 2  # centre horizontally
    grid_y = R.BODY_TOP

    # Column headers
    R.add_rect(s, grid_x, grid_y, label_w, 0.7, R.BG_ELEVATED, border=R.BORDER)
    for ci, col in enumerate(m["cols"]):
        cx = grid_x + label_w + ci * cell_w
        R.add_rect(s, cx, grid_y, cell_w, 0.7, R.BG_ELEVATED, border=R.BORDER)
        R.add_mono_label(s, cx + 0.1, grid_y + 0.2, cell_w - 0.2, 0.3,
                         col["label"], color=R.TEXT_SECONDARY, size=10,
                         align=PP_ALIGN.CENTER)

    # Body
    for ri, row in enumerate(m["rows"]):
        ry = grid_y + 0.7 + ri * cell_h
        R.add_rect(s, grid_x, ry, label_w, cell_h, R.BG_ELEVATED, border=R.BORDER)
        R.add_mono_label(s, grid_x + 0.15, ry + cell_h / 2 - 0.2, label_w - 0.3, 0.5,
                         row["label"], color=R.TEXT_SECONDARY, size=10)

        for ci, col in enumerate(m["cols"]):
            cx = grid_x + label_w + ci * cell_w
            cell = by_rc[(row["key"], col["key"])]
            shp = R.add_rect(s, cx, ry, cell_w, cell_h, R.BG_CARD, border=R.BORDER)
            if cell.get("is_treatment"):
                shp.line.color.rgb = R.ACCENT
                shp.line.width = Pt(2)
                R.add_rect(s, cx + 0.05, ry + 0.05, cell_w - 0.1, cell_h - 0.1, R.SURFACE)
                R.add_mono_label(s, cx + 0.15, ry + 0.15, cell_w - 0.3, 0.3,
                                 "TREATMENT", color=R.ACCENT, size=8,
                                 align=PP_ALIGN.CENTER)
            R.add_text(s, cx + 0.1, ry + 0.45, cell_w - 0.2, 0.7,
                       f"{cell['rate']:.2f}%",
                       font=R.SERIF, size=30, color=R.ACCENT,
                       align=PP_ALIGN.CENTER)
            R.add_mono_label(s, cx + 0.1, ry + 1.15, cell_w - 0.2, 0.3,
                             f"n = {cell['attempts']:,}",
                             color=R.TEXT_MUTED, size=10,
                             align=PP_ALIGN.CENTER)

    R.add_text(s, R.BODY_LEFT, R.CAPTION_TOP, R.BODY_MAX_W, 0.3,
               "Accent-bordered cells = treatment (the fouled player took it). The other two pool into control.",
               font=R.MONO, size=10, color=R.TEXT_MUTED)


def slide_per_league(prs, d):
    """Bespoke wide table with sig coloring + low-n italic."""
    s = R.add_blank_slide(prs)
    R.add_section_header(s, "PER-LEAGUE REPLICATION",
                         "The same test, *league by league*")

    blocks = d["primary"]["by_league"]

    headers = ["LEAGUE", "T. RATE", "T. N", "C. RATE", "C. N", "Z", "P (1-T)", "P (HOLM)", "SIG"]
    col_w = [2.3, 1.3, 0.9, 1.3, 1.1, 1.1, 1.2, 1.3, 1.5]
    col_x = [R.BODY_LEFT]
    for w in col_w[:-1]:
        col_x.append(col_x[-1] + w)

    header_y = R.BODY_TOP
    R.add_hline(s, R.BODY_LEFT, header_y - 0.05, sum(col_w),
                color=R.BORDER_LIGHT, pt=1)
    for i, hd in enumerate(headers):
        align = PP_ALIGN.LEFT if i == 0 else PP_ALIGN.RIGHT
        R.add_mono_label(s, col_x[i], header_y, col_w[i] - 0.1, 0.4,
                         hd, color=R.TEXT_MUTED, size=10, align=align)
    R.add_hline(s, R.BODY_LEFT, header_y + 0.45, sum(col_w),
                color=R.BORDER, pt=1)

    y = header_y + 0.6
    for blk in blocks:
        tt = blk["treatment"]; cc = blk["control"]; tst = blk["test"]
        low_n = tt["attempts"] < 30
        z_str = f"{tst['z_stat']:+.3f}" if tst["z_stat"] is not None else "n/a"
        p_str = f"{tst['p_value']:.4f}" if tst["p_value"] is not None else "n/a"
        sig = tst["p_holm"] < 0.05
        sig_str = "Yes" if sig else "No"
        sig_color = R.ACCENT if sig else R.TEXT_MUTED
        t_rate_color = R.TEXT_MUTED if low_n else R.TEXT

        R.add_text(s, col_x[0], y, col_w[0] - 0.1, 0.4, blk["label"],
                   font=R.SANS, size=13, color=R.TEXT)
        R.add_text(s, col_x[1], y, col_w[1] - 0.1, 0.4, f"{tt['rate']:.2f}%",
                   font=R.MONO, size=12, color=t_rate_color,
                   align=PP_ALIGN.RIGHT, italic=low_n)
        R.add_text(s, col_x[2], y, col_w[2] - 0.1, 0.4, f"{tt['attempts']}",
                   font=R.MONO, size=12, color=t_rate_color,
                   align=PP_ALIGN.RIGHT, italic=low_n)
        R.add_text(s, col_x[3], y, col_w[3] - 0.1, 0.4, f"{cc['rate']:.2f}%",
                   font=R.MONO, size=12, color=R.TEXT_SECONDARY,
                   align=PP_ALIGN.RIGHT)
        R.add_text(s, col_x[4], y, col_w[4] - 0.1, 0.4, f"{cc['attempts']:,}",
                   font=R.MONO, size=12, color=R.TEXT_SECONDARY,
                   align=PP_ALIGN.RIGHT)
        R.add_text(s, col_x[5], y, col_w[5] - 0.1, 0.4, z_str,
                   font=R.MONO, size=12, color=R.TEXT,
                   align=PP_ALIGN.RIGHT)
        R.add_text(s, col_x[6], y, col_w[6] - 0.1, 0.4, p_str,
                   font=R.MONO, size=12, color=R.TEXT,
                   align=PP_ALIGN.RIGHT)
        R.add_text(s, col_x[7], y, col_w[7] - 0.1, 0.4, f"{tst['p_holm']:.3f}",
                   font=R.MONO, size=12, color=R.TEXT,
                   align=PP_ALIGN.RIGHT)
        sig_tag = sig_str + (" · low n" if low_n else "")
        R.add_text(s, col_x[8], y, col_w[8] - 0.1, 0.4, sig_tag,
                   font=R.MONO, size=12, color=sig_color,
                   align=PP_ALIGN.RIGHT)
        y += 0.5

    md = d["metadata"]
    R.add_text(s, R.BODY_LEFT, R.CAPTION_TOP, R.BODY_MAX_W, 0.3,
               f"Cells of {md['treatment_n_by_league_min']}–{md['treatment_n_by_league_max']}. SIG = after a Holm "
               f"correction for five tests (smallest adjusted p = {d['robustness']['holm_min_p']:.3f}).",
               font=R.MONO, size=10, color=R.TEXT_MUTED)


def slide_conclusion(prs, d):
    tst = d["primary"]["test"]
    t = d["primary"]["treatment"]
    c = d["primary"]["control"]
    kt = d["keeper"]["treatment"]

    s = R.add_blank_slide(prs)
    R.add_section_header(s, "CONCLUSION", "What the data *says*")

    # Big headline with accent emphasis
    tb = R.textbox(s, R.BODY_LEFT, R.BODY_TOP, R.BODY_MAX_W, 1.0)
    p = tb.text_frame.paragraphs[0]
    R.add_run(p, "If he wants it, ",
              font=R.SERIF, size=32, color=R.TEXT)
    R.add_run(p, "the foul is no reason to say no.",
              font=R.SERIF, size=32, color=R.ACCENT, italic=True)

    R.add_text(s, R.BODY_LEFT, R.BODY_TOP + 1.2, R.BODY_MAX_W, 2.0,
               f"The fouled player scores {t['rate']:.2f}% of the kicks he takes himself, against {c['rate']:.2f}% for "
               f"everyone else: {sgn(tst['rate_diff_pp'], 2)} pp, with a plausible range of {sgn(tst['diff_ci_lo'])} to "
               f"{sgn(tst['diff_ci_hi'])}. Every check lands in the same place "
               f"({sgn(d['robustness']['adjusted']['gap_pp'], 2)} pp after controls). A drop bigger than about "
               f"{d['robustness']['tost']['smallest_margin_pp']:.1f} pp is unlikely. Fouls by the keeper stay open: "
               f"{kt['attempts']} kicks are too few to call.",
               font=R.SANS, size=15, color=R.TEXT_SECONDARY)

    R.add_text(s, R.BODY_LEFT, R.BODY_TOP + 3.4, R.BODY_MAX_W, 1.2,
               "→ These players chose to take it. The result is no reason to push the ball on someone who doesn't want it.",
               font=R.SANS, size=13, color=R.ACCENT, italic=True)


def slide_sources(prs, d):
    R.add_closing_slide(
        prs,
        headline="Full methodology, source code and data:",
        url="renball.com",
        project_path="/projects/01-penalty-analysis/",
        lines=[
            "→ methodology      formal H₀ / H₁, test assumptions, limitations",
            "→ analysis.html    interactive dashboard, live numbers from data.json",
            "→ code/build.py    Python pipeline: raw pickles → aggregated JSON",
        ],
    )


# ════════════════════════════════════════════════════════════════════════
# Main
# ════════════════════════════════════════════════════════════════════════
def main() -> None:
    with open(DATA_JSON, encoding="utf-8") as f:
        d = json.load(f)

    prs = R.create_deck()
    slide_title(prs, d)        # 1
    slide_tldr(prs, d)         # 2
    slide_theory(prs, d)       # 3
    slide_data(prs, d)         # 4
    slide_method(prs, d)       # 5
    slide_by_league(prs, d)    # 6
    slide_by_season(prs, d)    # 7
    slide_primary(prs, d)      # 8
    slide_robustness(prs, d)   # 9
    slide_null(prs, d)         # 10
    slide_keeper(prs, d)       # 11
    slide_taker(prs, d)        # 12
    slide_matrix(prs, d)       # 13
    slide_per_league(prs, d)   # 14
    slide_takeaways(prs, d)    # 15
    slide_limitations(prs, d)  # 16
    slide_conclusion(prs, d)   # 17
    slide_sources(prs, d)      # 18
    R.finalize_deck(prs)

    prs.save(OUTPUT_PPTX)
    size_kb = OUTPUT_PPTX.stat().st_size / 1024
    print(f"[OK] Wrote {OUTPUT_PPTX.relative_to(PROJECT_DIR)} "
          f"({size_kb:.1f} KB, {len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
