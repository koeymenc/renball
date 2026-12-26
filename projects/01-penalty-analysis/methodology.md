# Should the Fouled Player Take the Penalty Himself?

**Author:** CK
**Site:** [renball.com](https://renball.com)
**Date:** October 2026

---

## Abstract

An old football saying holds that the fouled player should not take the penalty himself: he has just been hit, he is agitated, and a team-mate should step up. This study tests it across the top 5 European leagues, linking every penalty to its own taker, fouled player and conceder, and compares the penalties the fouled player took himself (n = 570) with every other linked penalty (n = 2,965) using a one-tailed two-proportion z-test. The fouled player converts 78.60% and everyone else 78.95%, a gap of −0.36 pp (95% CI −4.19 to +3.15; p = 0.424 one-tailed). The 90% interval lies inside ±5 pp, so a large drop is unlikely (equivalence p = 0.007, with a margin chosen after the analysis). The result holds against alternative control groups, in four sensitivity samples, in a logistic regression that accounts for the taker's status, record and experience, home/away, league and season (−0.26 pp, 95% CI −3.63 to +3.25), and when players are compared with themselves (−1.95 pp, −6.63 to +2.77). One case stays open: when the goalkeeper made the foul, the fouled taker converts 75.95% of 79 kicks, too few to separate from the rest. Two side findings: defined from kicks before the match, a team's established taker converts only 1.74 pp more than other takers, and takers' conversion rates show no split-half repeatability (−0.08).

---

## 1. Research Question

> When a player wins a penalty, should he take it himself, or should a team-mate step up? Equivalently: does conversion drop when the fouled player takes the kick, relative to all other penalties?

### Hypotheses

- **H₀:** conversion_treatment = conversion_control
- **H₁:** conversion_treatment < conversion_control &nbsp;&nbsp; *(one-tailed)*

### Earlier work

Kuß, Kluttig and Stoll tested the German saying that the fouled player should not take the penalty himself on 835 Bundesliga penalties (August 1993 to February 2005). The fouled player scored 72.6% of his kicks and other takers 74.6%; neither the raw nor the adjusted comparison found a link. This study asks the same question of five leagues in recent seasons, and looks separately at fouls by the goalkeeper.

### Why one-tailed

The theory underpinning the test is directional. The taker has just been fouled (typically a body collision that left them on the ground) and is presumed physically jarred and emotionally agitated, which points one way: conversion *down*. When the goalkeeper himself made the foul, he is also presumed to have something to put right, which points the same way; that case is tested separately (§3.6). A two-tailed test would split α between an upward effect (which the theory does not predict) and the downward effect (which it does), reducing power against the prediction of interest. A one-tailed test directs the entire α=0.05 region to the predicted side. The two-tailed p-value is reported alongside (§4.1).

---

## 2. Data

**Sources:**
- FBref player-match data, consolidated into the local `FULL_DICT_ROWS` pickle (per-competition / per-season dictionaries of `ROWS_DICTS_SPECIALS` and `ROWS_DICTS_SUMMARY` DataFrames).

**Competitions:** Premier League (PL), La Liga (LALIGA), Serie A (SERIEA), Bundesliga (BUNDESLIGA), Ligue 1 (LIGUE1).

**Seasons:** 2017-2018 through 2023-2024.

**Unit of analysis:** one penalty.

**Sample size (used for the test):** 3,535 linked penalties in 3,249 matches: 86.0% of the 4,110 penalties in the 3,492 matches with any penalty event. 570 are in treatment, 2,965 in control. Shoot-outs are not included.

**Variables used:**
- `Performance_PKatt`: penalty attempted by this player in this match
- `Performance_PK`: penalty scored by this player in this match
- `Performance_PKwon`: penalty foul won by this player in this match (i.e. the fouled player)
- `Performance_PKcon`: penalty foul conceded by this player in this match
- `Pos`: playing position (GK / DF / MF / FW)
- `match_id`, `team_id`: used to tie the taker, the fouled player and the conceder to the same penalty
- `date`, `site`: the match date (for the taker's history before each kick) and home/away

**Cleaning & filtering decisions:**

1. **SPECIALS + SUMMARY merge.** For each competition, the per-season `ROWS_DICTS_SPECIALS` (contains `PKwon`, `PKcon`) and `ROWS_DICTS_SUMMARY` (contains `PK`, `PKatt`) DataFrames are concatenated across seasons and merged on the identification + match-context columns (`match_id`, `Player`, `team_id`, `Season`, etc.) with an outer join, producing one combined DataFrame per competition where every player–match row carries all four penalty fields.

2. **Loose penalty filter (descriptive only).** Matches are retained if any row has a non-zero value in any of `{PK, PKatt, PKwon, PKcon}`. This pool drives the page's *by league* and *by season* charts.

3. **Penalty-level linkage (used for the test).** The penalty columns are per player per match, so a penalty has to be reassembled from three rows: the taker (`PKatt`) and the fouled player (`PKwon`) on one team, the conceder (`PKcon`) on the other. Whenever a team took **exactly one penalty in a match**, those three are unambiguous (even if the opponent also had a penalty) and the penalty is linked. Attempts that cannot be linked are excluded:
    - 573 attempts where one team took two or more penalties in the match (which taker belongs to which foul is not recorded);
    - 1 attempt with no conceder recorded, and 1 where the opponent recorded two conceded penalties against one taken.

4. **Treatment construction.** A linked penalty is in the *treatment* group if its taker is also the player credited with `PKwon = 1`: the fouled player took it himself, whoever conceded the foul.

5. **Control construction.** Every other linked penalty: a team-mate of the fouled player took it, or no `PKwon` was recorded on the attacking team (handballs and unrecorded fouls). In the GK × taker 2×2 matrix (§4.7) the treatment is the top row and the control the bottom row.

6. **The taker before the kick.** For every attempt in the data (linked or not), sorted by date: the taker's earlier attempts and conversions (any club), and the team's *established taker*, the player who had taken the most penalties for that team before this match. 1,085 linked penalties were taken by the established taker and 1,908 by someone else; in 404 the team's history was tied and in 138 the team had no earlier penalty in the data.

---

## 3. Methodology

### 3.1 Primary test

Two-proportion z-test, one-tailed (alternative: treatment proportion smaller). For p̂₁ = k₁/n₁ (treatment) and p̂₂ = k₂/n₂ (control), pooled p̂ = (k₁ + k₂) / (n₁ + n₂):

$$
Z \;=\; \frac{\hat{p}_1 - \hat{p}_2}{\sqrt{\hat{p}(1-\hat{p})\left(\tfrac{1}{n_1}+\tfrac{1}{n_2}\right)}}
$$

P-value: P(Z ≤ z_obs). Reject H₀ if p < 0.05. Implementation: `statsmodels.stats.proportion.proportions_ztest([k_t, k_c], [n_t, n_c], alternative='smaller')`.

### 3.2 Intervals and power

95% Wilson intervals on each proportion (`proportion_confint(..., method='wilson')`), chosen over the normal approximation because some of the cells reported here are small and Wilson is well-behaved at moderate n. The difference treatment − control gets a 95% Newcombe (hybrid Wilson) interval (`confint_proportions_2indep(..., method='newcomb')`).

**Minimum detectable effect.** The smallest drop below the control rate that the one-tailed test at α = 0.05 detects with 80% power, given the observed cell sizes (Cohen's *h* via `proportion_effectsize`, `NormalIndPower`).

### 3.3 Equivalence test (TOST)

"Not significant" does not mean "no difference". To test for *no practical difference*, two one-sided z-tests (unpooled standard error) check whether the gap lies inside a margin. Equivalence holds when both one-sided tests reject at α = 0.05, i.e. when the 90% interval for the gap (Newcombe, α = 0.10) lies entirely inside the margin. The smallest margin for which equivalence would hold is the larger absolute bound of that 90% interval.

**The margins.** The primary margin is ±5 pp, about one extra miss in every twenty penalties, with a looser ±10 pp as the secondary margin. The ±5 pp margin is a judgement about the decision the study informs: a drop that big would be reason to switch takers. Both margins were chosen after the analysis, not before; they were not pre-registered, which is one reason the managers' takeaway is labelled Moderate rather than Strong (§5).

### 3.4 Bayesian check

Each conversion rate gets a flat Beta(1, 1) prior; the posteriors are Beta(1 + k, 1 + n − k). The posterior of the gap is simulated with 400,000 draws (fixed seed) and summarised as the probability that the treatment rate is lower, the probability that the drop exceeds each margin (±5 pp and the looser ±10 pp), and a 95% credible interval (equal-tailed).

### 3.5 Adjusted model

Who takes the kick is chosen, not random. A logistic regression accounts for what was known about the taker before he stepped up, plus the match context:

```
scored ~ treat + established + record + experience + home + C(league) + C(season)
```

- `established`: he had taken the most penalties for this team before this match (§2, step 6). Defining the role from the whole season instead would leak the outcome: a taker who misses can lose the job, so his misses get filed under "someone else" (§4.5).
- `record`: his earlier conversion rate, shrunk toward the overall rate with 20 pseudo-attempts (empirical-Bayes style, so three kicks don't count as a track record), on the logit scale. Only kicks before this match count; a leave-one-out career rate would correlate negatively with the outcome by construction.
- `experience`: log(1 + earlier attempts).
- `home`, league and season fixed effects.

Standard errors are clustered by taker (822 takers). The gap is reported in percentage points as the average marginal effect of `treat` (predicted conversion with the flag set to 1 minus with it set to 0, averaged over all 3,535 penalties), with a 95% interval from 1,000 cluster-bootstrap resamples of takers.

### 3.6 Alternative controls, sensitivity samples and keeper fouls

The pooled control mixes different situations, so the comparison is repeated against narrower groups, and the sample is cut four ways:

- **Excluding penalties with no fouled player recorded**: drops handballs and unrecorded fouls from the control, so the fouled player's kicks are compared with kicks a team-mate took for him.
- **Outfielder fouls and handballs only**: drops every penalty the goalkeeper gave away, from both groups.
- **Without 2017-2018**: the season with the lowest conversion in the descriptive data (§4.8).
- **Established takers only / other takers only**: both groups restricted to the same taker status.
- **Adding clear cases from matches with 2+ penalties**: when one man won and took all of his team's penalties, or none of the takers had won any, the side is known even though the individual kicks can't be linked. This adds 183 penalties, compared with the no-handball control.

**The same players.** Players who took both kinds of penalty, ones they had won and ones a team-mate had won, are compared with themselves. The within-player gaps are pooled with Mantel-Haenszel weights, with a 95% interval from 5,000 bootstrap resamples of players. This removes any fixed difference in quality between the two groups of takers.

**Keeper fouls.** The narrowest version of the theory needs the goalkeeper to have made the foul. That subset of the treatment is compared with the same control, and with keeper fouls that someone else took.

### 3.7 Per-league tests and multiple comparisons

The primary test is repeated within each league. Treatment cells run from 86 to 128; the five p-values are adjusted with Holm's step-down procedure (`statsmodels.stats.multitest.multipletests(method='holm')`).

### 3.8 Taker repeatability

If penalty conversion were a stable skill, a taker's record would be a confounder worth more than a shrunk rate. For the 126 players with at least 10 kicks in the data, kicks are ordered by date and split into alternate halves; the correlation between the two halves' conversion rates, stepped up with the Spearman-Brown formula, estimates the reliability of a full record. The 95% interval comes from 1,000 bootstrap resamples of takers. Where a player took two penalties in one match and scored one, the order within the match is unknown; the scored kick is assumed first.

### 3.9 Assumptions and how they are met

- *Independence within and between groups.* Each linked penalty is a distinct (match, team) pair: a team contributes at most one penalty per match, and treatment and control are disjoint by construction. The same taker can appear in many matches; the adjusted model clusters by taker.
- *Approximate normality of the sampling distribution.* The rule of thumb (n·p̂ ≥ 10 and n·(1−p̂) ≥ 10) holds for the treatment cell (448 conversions, 122 misses) and for the keeper-foul subset (60 conversions, 19 misses).
- *Same underlying population.* All penalties are in-game (non-shootout) top-5-league penalties, from a single consolidated FBref-derived dataset.

### 3.10 Software

- Python 3.12 (project venv at repo root)
- `pandas`, `numpy`: data wrangling, penalty linkage, taker histories
- `statsmodels`: `proportions_ztest`, `proportion_confint`, `confint_proportions_2indep`, `NormalIndPower`, `glm` (Binomial), `multipletests`
- `scipy`: normal tail probabilities for the equivalence test
- Output: JSON to `data/data.json`; Chart.js page at `analysis.html`

---

## 4. Results

> All numbers in this section come from `code/build.py` → `data/data.json` and are surfaced live on the analysis page.

### 4.1 Primary test (pooled across leagues)

| Group | n (penalties) | Conversions | Rate | 95% CI (Wilson) |
|---|---:|---:|---:|---|
| Treatment: fouled player took it himself | 570 | 448 | 78.60% | [75.04%, 81.77%] |
| Control: all other penalties | 2,965 | 2,341 | 78.95% | [77.45%, 80.38%] |

- Difference: **−0.36 pp** (treatment − control), 95% CI **[−4.19, +3.15] pp** (Newcombe)
- z = **−0.192**
- p = **0.424** (one-tailed); two-tailed p = 0.848
- Minimum detectable effect (80% power): **4.85 pp**
- **Verdict: fail to reject H₀ at α = 0.05.**

2 more goals in 570 kicks would have closed the gap.

### 4.2 Bounding the null

- **Equivalence, primary margin (±5 pp):** 90% CI for the gap [−3.55, +2.61] pp; TOST p = 0.007. The interval lies inside the margin.
- **Equivalence, looser ±10 pp margin:** also met. The smallest margin for which equivalence would hold is 3.6 pp.
- **Bayesian (Beta(1, 1) priors):** probability that the fouled taker converts less = 58.7%; probability that the drop exceeds 5 pp = 0.9%; probability that the gap lies within ±5 pp = 99.0%. Posterior median −0.41 pp, 95% credible interval [−4.19, +3.16] pp.

Both views agree: a drop of 5 pp is unlikely, a small one is not ruled out.

### 4.3 Adjusted model

Average marginal effect of the treatment: **−0.26 pp, 95% CI [−3.63, +3.25]** (cluster bootstrap, 1,000 resamples; n = 3,535 penalties, 822 takers).

| Term | Odds ratio | 95% CI | p (two-tailed) |
|---|---:|---|---:|
| Fouled player took it himself (treatment) | 0.98 | [0.80, 1.21] | 0.882 |
| Team's established taker at kick time | 1.07 | [0.86, 1.34] | 0.544 |
| Prior conversion record (shrunk, logit) | 0.76 | [0.46, 1.25] | 0.276 |
| Prior penalties taken (log) | 1.10 | [0.99, 1.23] | 0.085 |
| Home side | 1.07 | [0.91, 1.26] | 0.421 |

Accounting for the taker and the context barely moves the gap. None of the taker covariates is clearly predictive, consistent with §4.5.

**The same players.** 220 players took both kinds: 464 kicks they had won themselves and 1,078 a team-mate had won. Within player the gap is **−1.95 pp, 95% CI [−6.63, +2.77]**.

### 4.4 Alternative controls and sensitivity samples

| Check | Treatment | Comparison | Gap (pp) | 95% CI | p (one-tailed) |
|---|---:|---:|---:|---|---:|
| All other penalties (primary) | 78.60% (570) | 78.95% (2,965) | −0.36 | [−4.19, +3.15] | 0.424 |
| Excluding penalties with no fouled player recorded | 78.60% (570) | 79.18% (2,099) | −0.58 | [−4.52, +3.06] | 0.381 |
| Outfielder fouls and handballs only | 79.02% (491) | 79.00% (2,762) | +0.02 | [−4.07, +3.73] | 0.504 |
| Without 2017-2018 (lowest-converting season) | 79.67% (482) | 79.81% (2,586) | −0.15 | [−4.25, +3.56] | 0.471 |
| Established takers only, both groups | 78.03% (173) | 80.92% (912) | −2.89 | [−10.05, +3.25] | 0.190 |
| Other takers only, both groups | 80.31% (320) | 78.40% (1,588) | +1.91 | [−3.18, +6.41] | 0.777 |
| Adding clear cases from matches with 2+ penalties (no handballs) | 78.72% (578) | 79.33% (2,274) | −0.61 | [−4.48, +2.97] | 0.373 |

Every interval includes zero. Splitting by taker status gives gaps in opposite directions (−2.89 pp for established takers, +1.91 pp for the others), both with wide intervals.

**Keeper fouls.** When the goalkeeper conceded the foul, the fouled taker converted 60 of 79 (75.95%, 95% CI [65.46%, 84.03%]). Against the same control the gap is −3.01 pp (95% CI [−13.59, +5.21], p = 0.259 one-tailed) and against keeper fouls someone else took (78.33% of 203) it is −2.38 pp ([−14.04, +7.79]). With this cell size only a drop of about 12.6 pp would be detected with 80% power, so the question stays open.

### 4.5 The taker

**Who takes it.** 30.4% of treatment penalties (173 of 570) were taken by the team's established taker, against 30.8% of control penalties: the two groups of takers look alike.

**The established taker's edge** (defined from kicks before the match):

| League | Established taker | Other takers | Gap (pp) | 95% CI |
|---|---:|---:|---:|---|
| All five leagues | 80.46% (1,085) | 78.72% (1,908) | +1.74 | [−1.30, +4.68] |
| Serie A | 79.49% (312) | 78.24% (432) | +1.25 | [−4.79, +7.07] |
| La Liga | 79.45% (219) | 77.17% (381) | +2.29 | [−4.75, +8.86] |
| Premier League | 80.73% (218) | 79.45% (326) | +1.29 | [−5.74, +7.93] |
| Bundesliga | 84.81% (158) | 78.33% (323) | +6.48 | [−1.16, +13.25] |
| Ligue 1 | 79.21% (178) | 80.27% (446) | −1.06 | [−8.45, +5.56] |

**The leak.** Defining the established taker from the whole season (the player with the most attempts for the team that season, later kicks included) gives 83.00% (2,259) vs 71.63% (1,276), a gap of +11.37 pp [+8.48, +14.31]. Much of that is likely the outcome leaking into the label (a taker who misses can lose the job); only the before-the-kick definition is used in the model.

**Repeatability.** Across 126 takers with at least 10 kicks (2,091 kicks), the split-half correlation is −0.04; the Spearman-Brown reliability is **−0.08, 95% CI [−0.47, 0.18]**. Over samples of this size, a taker's conversion record carries no detectable information about his other kicks.

### 4.6 Per-league replication

Per-league treatment cells run from 86 to 128 penalties, enough to describe but not to rank leagues:

| League | Treatment rate (n) | Control rate (n) | Z | p (one-tailed) | p (Holm) |
|---|---:|---:|---:|---:|---:|
| Serie A | 74.77% (111) | 79.19% (716) | −1.055 | 0.146 | 0.728 |
| La Liga | 73.11% (119) | 77.56% (615) | −1.054 | 0.146 | 0.728 |
| Premier League | 85.71% (126) | 78.63% (496) | +1.778 | 0.962 | 1.000 |
| Bundesliga | 79.07% (86) | 79.56% (499) | −0.104 | 0.459 | 1.000 |
| Ligue 1 | 79.69% (128) | 79.81% (639) | −0.032 | 0.487 | 1.000 |

No league clears α = 0.05, before or after Holm's correction for five tests. The pooled test is the only inference to take seriously.

### 4.7 2×2 matrix (context)

The treatment is the top row of a 2×2 of (GK conceded the foul) × (taker was the fouled player):

|                                  | GK conceded the foul | Outfielder conceded the foul |
|----------------------------------|---|---|
| Taker = the player who was fouled (treatment) | **75.95% (n=79)** | **79.02% (n=491)** |
| Taker = not the fouled player (incl. handballs) | 78.33% (n=203) | 79.00% (n=2,762) |

Three cells cluster tightly; the keeper-foul cell sits lower, on far fewer kicks.

### 4.8 Descriptive context

Across all 4,110 penalties (loose filter), conversion by season ranges from 72.59% (2017-2018) to 80.79% (2021-2022). The lowest season sits clearly below the others; it is dropped in one sensitivity check (§4.4), and the adjusted model includes season fixed effects.

---

## 5. Practical takeaways

### Evidence labels

- **Strong**: large sample; the 95% interval excludes zero (or, for a "no effect" claim, sits inside a pre-stated equivalence margin); survives the main controls; holds across leagues or seasons.
- **Moderate**: consistent direction and plausible size, with one gap: the interval touches zero, a single method or sample, or only partial replication.
- **Exploratory**: small samples, an interval that comfortably includes zero, untested confounders, or a pattern found by looking rather than tested. A question worth asking, not advice.

### Who should care

- **Managers (match-day decisions): Moderate.** The foul alone is no reason to take the ball off him: −0.4 pp, plausibly anywhere from −4.2 to +3.1. The gap sits inside ±5 pp, survives the controls and holds against every alternative group. It is not Strong because the margin was set after the analysis and because the players in the data chose to take the kick.
- **Coaches (training & tactics): Exploratory.** Being the team's established taker adds little: +1.7 pp over other takers (−1.3 to +4.7), higher in 4 of 5 leagues. The interval includes zero.
- **Clubs (recruitment): Moderate.** Don't pay for a penalty record: split-half reliability of −0.08 (95% CI −0.47 to 0.18) across 126 takers. The upper bound rules out a strongly repeatable conversion rate over samples of this size; it rests on one method and one dataset, hence Moderate.
- **Agents: no defensible claim** from this study.

---

## 6. Limitations

- **Taking it is a choice.** A player who was really shaken may have handed the ball over, so the treatment group holds players who felt able to take it. The result is no reason to push the ball on someone who does not want it. The model accounts for the taker's status, record and experience before the kick, but not for what the bench sees on the day: confidence, a knock, who asked for the ball.
- **Small effects can hide.** The minimum detectable effect at α = 0.05 one-tailed and 80% power is 4.85 pp. A real drop of a point or two would usually go unseen.
- **Keeper fouls are not settled.** On 79 kicks the minimum detectable effect is about 12.6 pp.
- **Equivalence margins chosen after the analysis.** The ±5 pp and ±10 pp margins (§3.3) were set once results were known, so the equivalence tests are yardsticks rather than pre-registered tests.
- **No score-state / time controls.** Conversion rates might vary by minute or scoreline; the player-match table carries neither.
- **No goalkeeper effect.** Some goalkeepers save more penalties than others; the facing goalkeeper is not modelled.
- **Heterogeneous control.** The primary control pools penalties with no recorded fouled player (handballs, unrecorded fouls), which are not the same bench decision; §4.4 shows the result does not depend on them.
- **Unlinked penalties.** 575 of the 4,110 penalties cannot be tied to one taker, fouled player and conceder, almost all because one team took two or more in the match. If those penalties differ systematically, the linked sample is not fully representative.
- **No injury observation.** The dataset records who was fouled, not whether he was injured or rattled, so the treatment only approximates the mechanism behind the saying.
- **FBref attribution edge cases.** Some `PKcon` allocations in goal-mouth scrambles depend on FBref's labelling and could carry small measurement error.

---

## 7. Conclusion

The old saying does not show up in the data. Players who take the penalty they won convert 78.60%, everyone else 78.95% (−0.36 pp), and every alternative control group, the adjusted model and the within-player comparison are compatible with no difference. A drop bigger than about 3.6 pp is unlikely; a smaller one could still be there. Whether the goalkeeper's own foul changes the picture needs more kicks than the 79 available.

The practical takeaway: if he wants the ball and would be trusted with it on any other day, the foul alone is no reason to take it off him.

---

## References

1. FBref: *Player-match penalty statistics by league and season.* https://fbref.com
2. statsmodels: *proportions_ztest*, *confint_proportions_2indep*, *GLM*, *multipletests* documentation. https://www.statsmodels.org/
3. Wilson, E. B. (1927). *Probable Inference, the Law of Succession, and Statistical Inference.* JASA.
4. Newcombe, R. G. (1998). *Interval estimation for the difference between independent proportions: comparison of eleven methods.* Statistics in Medicine.
5. Schuirmann, D. J. (1987). *A comparison of the two one-sided tests procedure and the power approach for assessing the equivalence of average bioavailability.* Journal of Pharmacokinetics and Biopharmaceutics.
6. Holm, S. (1979). *A simple sequentially rejective multiple test procedure.* Scandinavian Journal of Statistics.
7. Cameron, A. C., Gelbach, J. B. & Miller, D. L. (2008). *Bootstrap-based improvements for inference with clustered errors.* Review of Economics and Statistics.
8. Kuß, O., Kluttig, A. & Stoll, O. *The fouled player should not take the penalty himself.* Conference abstract, GMDS 2006. https://gmds2006.imise.uni-leipzig.de/Abstracts/29.pdf

---

*Methodology document generated alongside [analysis.html](analysis.html) and [slides.pdf](slides.pdf). Source code: [`code/build.py`](code/build.py).*
