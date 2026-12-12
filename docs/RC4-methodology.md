# BlackBook Football Index · RC4

Effective 12 December 2026 · Approved calibration 5 · Supersedes RC3

RC4 measures the performance of a club or player over time. Each starts at **1,000**. A completed fixture changes the sporting reference. Market orders do not enter the calculation. The [release register](../rc4/current.json) identifies the official repository snapshot. A trading venue may still be running an earlier release.

## Eligible matches

The series begins in 2014/15. It covers the Premier League, La Liga, Serie A, Bundesliga and Ligue 1, plus the Champions League, Europa League and Conference League including qualifying. Only completed fixtures marked Played count. Domestic cups, national teams and friendlies are excluded.

The engine processes matches by date. Everyone playing on the same date uses evidence through the previous date. A player carries history across clubs under the same provider ID. The historical index includes players outside the current trading roster.

## What counts as an expectation

The forecast estimates performance before kickoff. For example, a forecast of 1.09 goals per 90 gives a benchmark of about 0.73 goals for 60 minutes. It does not sum the probabilities of shots taken during the match. Actual minutes and attempts determine exposure for the post-match comparison.

- Start with the average for the role, competition and venue. Fall back to the global role if the local sample has fewer than 30 equivalent observations. A statistic without adequate evidence contributes zero surprise.
- For each metric, personal weight stays at zero through 90 full-match equivalents of usable evidence. It then rises linearly to 70% at 120. The cohort retains 30% of the contextual forecast at maturity. A club earns one equivalent per full match observed for that statistic.
- Long-term evidence halves every 720 days for players and 900 days for clubs. Recent evidence halves every 45 days and can contribute up to 25% of personal form. A confirmed zero-minute lineup entry reduces recent evidence by 5%. Missing lineup records alone produce no penalty.
- Opponent defensive strength adjusts goals, other shots on target and big chances missed. Opponent attack adjusts concessions and other saves. The adjustment uses the square root of the opponent’s maturity-adjusted strength ratio.

Goal forecasts for clubs use initial means of 1.45 at home, 1.15 away and 1.30 at neutral venues until evidence is sufficient. Means are bounded between 0.15 and 3.10. A Skellam goal-difference distribution with a Dixon–Coles low-score adjustment gives win, draw and loss probabilities. The adjustment is fitted in 30-day periods using prior samples and stays zero below 100 samples.

## Statistical performance

For each statistic, subtract its forecast from the observation and divide by the estimated standard deviation. Count variance allows overdispersion. Rates use binomial variance on observed attempts. Variance has a floor of 0.09. Clip each standardized difference to ±3.

Blend **65% cohort surprise and 35% contextual surprise**. The cohort therefore matters even after the personal forecast matures. Reverse the sign of adverse events such as errors and missed chances. Sum the weighted results, divide by 1.65 and clip to ±1 to obtain the statistical score S.

| Role | Finishing | Creation | Progression | Possession | Defence | Keeping | Delivery | Discipline |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Striker | 60 | 15 | 5 | 5 | 2 | 0 | 8 | 5 |
| Winger | 30 | 25 | 20 | 7 | 3 | 0 | 10 | 5 |
| Attacking midfielder | 20 | 35 | 15 | 12 | 5 | 0 | 8 | 5 |
| Central midfielder | 7 | 18 | 25 | 25 | 15 | 0 | 5 | 5 |
| Defensive midfielder | 3 | 7 | 15 | 25 | 40 | 0 | 3 | 7 |
| Full-back or wing-back | 5 | 12 | 15 | 10 | 40 | 0 | 12 | 6 |
| Centre-back | 2 | 2 | 6 | 12 | 68 | 0 | 2 | 8 |
| Goalkeeper | 0 | 1 | 5 | 5 | 5 | 75 | 4 | 5 |
| Unknown | 15 | 15 | 15 | 15 | 20 | 5 | 7 | 8 |
| Club | 28 | 12 | 8 | 12 | 20 | 10 | 5 | 5 |

Each row totals 100%. Within striker finishing, goals receive 85%, other shots on target 8%, missed big chances 5% and offsides 2%. The latter two reduce the score. See [metric definitions and weights](../rc4/model.py) for every component.

An observed player profile uses sparse event counters, where an omitted event is treated as zero. A missing profile contributes no statistical surprise and keeps its result component. Missing weights are never redistributed. A full club profile requires at least 11 observed players and coverage of all participating players. Otherwise only goals and concessions remain available for the statistical score. Profile completeness and personal maturity are separate.

## Results and reference changes

Expected result utility E equals P(win) + P(draw)/3. Actual utility A equals 1 for a win, 1/3 for a draw and 0 for a loss.

### Clubs

The club score is **50% statistical performance and 50% result**. The result score starts with the following values.

| Outcome | Result score |
|---|---|
| Win | 0.50 + 0.35 × (0.50 − E) |
| Draw | 2.40 × (0.425 − E) |
| Loss | −0.70 + 0.35 × (0.50 − E) |

For each goal of margin beyond the first, add 6/65 on a win or subtract 6/65 on a loss, up to two increments. Clip the result score to ±1. Average it with S to obtain q.

For example, a club with E = 0.70 wins 2–1 and records S = 0.30. Its result score is 0.43 and q is 0.365. At a reference of 1,000 with no weekly restriction, the log change is 0.06 × 0.365 = 0.0219. Its new reference is about **1,022.14**. A draw with the same E and S would produce a result score of −0.66 and q of −0.18.

### Players

Set x = 0.85S + 0.15(A − E). Early performances have greater influence in both directions. Let f = max(0, 1 − prior minutes / 8,100). Compute q by clipping the following expression to ±1 and multiplying by min(1, minutes / 90).

```text
0.35x + 0.70x³ + 0.35fx(1 − x²)
```

This adjustment fades with total minutes. The separate maturity calculation depends on usable evidence for each statistic.

### Compounding and limits

Let d = ln(previous reference / 1,000). For positive q, divide q by 1 + (1 − q²)D.

- Clubs use D = 0.90 × max(0, d − 0.55) + 4 × clip(d − 1.35, 0, 0.37).
- Players use D = 90 × max(0, d − 1.50)².

For negative q, divide by 1 + k × max(0, −d), with k = 3 for clubs and 1 for players. The reference level affects the size of an update only after scoring.

Multiply the adjusted score by 0.06 for clubs or 0.08 for players. Round to millionths of a log return and restrict the move against the prior six days of net changes. The seven-day limits are ±0.10 for clubs and ±0.12 for players. A restriction cannot reverse the direction of a move. Multiply the previous reference by exp(log change) and round to six decimals. Clubs have a floor of 500. A log cap of 0.06 corresponds to about +6.18% or −5.82% in price. Idle days do not move the reference.

## Bands and pairs

The post-match base log width is 0.035 for a full profile and 0.060 for a partial profile. Density has no variable effect. Directional skew equals approximately 0.75 × tanh(log change / scale), with scale 0.040 for clubs and 0.015 for players. Multiply the base by 1 − skew on the downside and 1 + skew on the upside. Apply those log distances around the new reference.

For a **club** reference change of at least 2% in absolute price terms, the counter-side limit stays at least one micro-unit beyond the reconstructed previous reference in the direction of the move. This protects the direction relative to the prior reference. A trader’s entry price, fees and execution still determine profit.

Pairs use alphabetical ticker order. Divide the first reference by the second and multiply by 1,000. Inherit the wider percentage distance on each side independently. The [approved roster](../rc4/releases/2026-12-11/markets.csv) contains 15 clubs, 14 players and eight pairs. OSI retains its history outside that roster. LMY/RAPH and MBP/VJR replace the former Yamal–Mbappé and Vinícius–Raphinha combinations.

## Evidence and limitations

The initial release covers 29,622 fixtures through 11 December 2026. The source has known gaps, including 370 Premier League games in 2017/18. Calibration used historical examples and has no independent holdout. The [replay notes](../rc4/README.md) cover inputs, coverage and prior versions. The [update guide](../README.md) explains how to reproduce a release.
