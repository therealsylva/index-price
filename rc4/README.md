# RC4 football replay · official methodology

[RC4](../docs/RC4-methodology.md) supersedes RC3. The approved fifth calibration keeps clubs at 50/50 and players at 85/15. It was calibrated on the historical replay using indicative tiers and named examples. It has no independent holdout. The official release pointer is [current.json](current.json). See the [update guide](../README.md) for publication.

From the repository root with Python 3.12, use a fresh output directory outside the repository.

```sh
python -m pip install -r rc4/requirements.txt
python rc4/run.py /path/to/opta /tmp/rc4-output --through 2026-12-11
```

Supply fixtures.parquet, lineups.parquet and player_stats.parquet from the same [PannaData Opta release](https://github.com/peteowen1/pannadata/releases/tag/opta-latest). The opta_ filename prefix is optional. The upstream release changes over time. Preserve the source snapshot privately for reproduction. No raw data goes to GitHub. For a later date supply a refreshed complete snapshot and a new output folder. Each run rebuilds from 2014/15. It does not post, merge or deploy.

## Outputs

- index.csv contains last references, indicative lower and upper limits, latest role, exposure and comparison columns. Compare rc3_reference with rc4_on_rc3_date for the RC3 publication day, December 9 in this run. These are same-calendar-date comparisons with different fixture histories and entity coverage. The RC3 snapshot is read from the checked-out state/current.json. Names use exact RC3 IDs when available.
- movements.csv contains per-appearance and per-club changes. Divide integer prices by one million and log returns by one million. Missing goal forecasts mean insufficient prior evidence. The utility field uses 1 for a win, 1/3 for a draw and 0 for a loss.
- fixtures.csv contains the schedule, score, expected goals and profile counts. summary.json records counts by season and for the recovered European window as [full, partial]. Only a completed run writes summary.json.

## Calculation choices

The eight competitions include UEFA qualifying. Only Played rows are used. All forecasts use state through the prior date. Home and away participants are committed together. Substitute roles use prior assignments where known. UNK is a fallback. Registered players outside the supplied lineups cannot be identified reliably.

The calculator uses NumPy cohort statistics and SciPy distributions and optimization. Counts use Poisson variance with a bounded negative-binomial overdispersion estimate. Rates use binomial variance on observed attempts. The cohort uses role, competition and venue, backing off to global role under 30 equivalent observations. Sparse event counters within an observed provider row are interpreted as zero. Missing profiles have neutral statistical contribution for unavailable fields. No missing weight is transferred. Goals and concessions still count for clubs with partial data. Partial player profiles can earn the minutes-weighted result component.

Per-metric personalization starts after 90 equivalent appearances and rises to 70% at 120. Long evidence has a 720/900 day player/club half-life. Recent evidence uses a provisional 45-day half-life, with up to 25% influence on personal form. Confirmed zero minutes reduce recent evidence by 5%. Goal-related expectations use opponent attack or defence. The goal difference model uses Skellam probabilities with a Dixon–Coles low-score correction fitted every 30 days from prior forecasts. Other contextual coefficients are heuristic. This is a moment-based candidate, not a fully fitted regression suite.

## RC4 scoring

The statistical score blends 65% cohort and 35% contextual standardized deviations. For players, combine 85% of the performance score with 15% of realized minus expected team utility. With q denoting this blend and f = max(0, 1 − prior minutes / 8100), apply 0.35q + 0.70q³ + 0.35fq(1 − q²) clipped to ±1, prorated for minutes up to 90. Strikers retain a 60% finishing budget. Within that budget, goals take 85%, other shots on target 8%, big chances missed 5% and offsides 2%. The last two enter negatively. All other roles retain their prior weights.

For clubs let E be pre-match expected utility P(win) + P(draw)/3. It is not a win probability. Use the following result scores.

- Win = 0.50 + 0.35 × (0.50 − E)
- Draw = 2.40 × (0.425 − E)
- Loss = −0.70 + 0.35 × (0.50 − E)

Add 6/65 per extra goal of margin up to a three-goal margin to the signed result magnitude. Bound the result and the statistical performance independently to [−1, 1]. The pre-dampening club score is their arithmetic mean. No result override follows the blend. The outcome coefficients above are hand-set. The statistical half uses 65% standardized deviation from the cohort and 35% from the contextual forecast. These benchmarks can coincide before maturity. Opponent adjustments apply to selected metrics only.

In fixtures.csv the home and away result_score and stat_score columns contain the bounded inputs. The corresponding combined column is their mean, before price dampening and movement limits.

The valuation step dampens repeated moves away from the initial 1,000. This uses the prior sporting reference only after forecasting. Let d = ln(reference / 1000) and q be the bounded score after exposure weighting. Divide positive scores by 1 + (1 − q²) × D, using these curves.

- Clubs use D = 0.90 × max(0, d − 0.55) + 4 × clip(d − 1.35, 0, 0.37).
- Players use D = 90 × max(0, d − 1.50)². This begins near 4,482. It strongly attenuates ordinary positive scores above that level. At 6,000 a small positive score retains roughly 12% of its original sensitivity. A score of +1 keeps the full cap.

For negative scores divide by 1 + k × max(0, log(1000 / reference)), with k = 3 for clubs and 1 for players. There is no change on idle days. This reduces upside sensitivity for high references and downside sensitivity below genesis.

The single-game log caps remain 6% for clubs and 8% for players. The seven-day net limits remain 10% and 12%. The club floor is 500. Indicative bands use the v3 reserve without density variation and constrain the counter-side for club moves of at least 2%.

## Approved replay through December 11, 2026

The new markets.csv ranks 15 clubs, 14 athletes and eight alphabetical pairs separately. The selection uses the November 6 roster, excluding OSI from the shortlist while retaining historical records. LMY/RAPH and MBP/VJR replace the Yamal–Mbappé and Vinícius–Raphinha pairs. Pair values use 1,000 times the ratio and the wider leg percentage on each side. This is an approved RC4 roster. League eligibility is manually reviewed. No live instrument IDs, orders or positions change.

Club gains encounter resistance later, then stronger resistance above about 3,857. Early player moves respond more in both directions until 8,100 prior minutes. These are shared rules. On 29,622 games, Liverpool rose from 3,494 to 3,792 but fell from tenth to twelfth among recently active clubs. Palmer rose from 1,508 to 1,741 and from 153rd to 119th among recently active players. Recent means played since July 1, 2026. All 928,471 updates passed continuity and single-game cap checks. Both club scores matched the 50/50 rule in every game. The supplied data gaps below still apply.

## Historical candidate 4 replay through December 11, 2026

The ranking comparison includes entities with an eligible appearance since July 1, 2026. This is a display filter only. All historical entities retain their computed values in index.csv. Filter last_played by that date and sort reference descending within players and clubs separately. The review targets influenced parameter selection. The engine does not use names or IDs to adjust valuations.

| Player | Prior | Candidate 4 |
|---|---:|---:|
| Mbappé | 6,597 | 5,977 |
| Kane | 5,635 | 5,884 |
| Haaland | 3,413 | 5,068 |
| Dembélé | 3,118 | 3,942 |
| Olise | 3,523 | 3,905 |
| Raphinha | 2,777 | 3,434 |
| Yamal | 2,882 | 3,204 |

Bayern led at 7,747, followed by Madrid at 7,087 and Barcelona at 6,996. Only 68 of 6,574 recently active players reached 2,000. The median was 999. The player curve and rank stability need independent forward evaluation, especially sensitivity near the upper tier. No single-match cap was hit. The 50/50 score check passed on both sides of every fixture. These results do not change production.

## Historical candidate 3 replay

Across 29,622 fixtures all 59,244 club scores equalled the arithmetic mean of the two exported component scores. All 24,069 player references matched candidate 2. At December 9 the leading clubs were Bayern 11,239, Madrid 10,923 and Barcelona 10,282. No further range tuning was applied. The prior calibration targets no longer hold.

## Candidate 2 historical calibration record (65% result, 35% statistics)

We compared global scoring variants against the requested club ordering and RC3 ranges on the replay history itself. There are no name or ID overrides. The reference feedback, draw curve and margin settings are experimental. This is in-sample calibration, so the ordering is not independent evidence of accuracy.

| Same day, 9 December 2026 | RC3 | RC4 first | RC4 candidate 2 |
|---|---:|---:|---:|
| Bayern | 8,032 | 778,500 | 7,765 |
| Real Madrid | 7,155 | 1,783,830 | 7,598 |
| Barcelona | 7,060 | 1,142,315 | 7,551 |
| PSG | 6,865 | 741,952 | 6,812 |
| Manchester City | 2,675 | 368,652 | 5,177 |
| Arsenal | 2,934 | 87,534 | 4,031 |

Across fixtures with expected utility at least 0.60, geometric mean changes were +1.53% for 2,376 wins, −1.92% for 582 draws and −3.09% for 446 losses. Below 0.35 they were +2.61%, +0.92% and −1.99%. No single-match cap was hit. Among matched IDs with both December 9 values the Spearman rank correlation was 0.739 for 353 clubs and 0.284 for 12,060 players. Player stability needs further review.

The input supplied 29,622 distinct matches from 5 August 2014 through 11 December 2026. The replay covered 612 clubs and 24,069 players. Of 928,471 movement rows, none broke continuity or exceeded the single-match cap. All final prices matched the last movement and lay within their bands.

The raw fixture list has gaps, including 370 EPL games in 2017/18. A full profile here requires at least 11 active players on each side and recorded event evidence for each active player. 23,420 games passed, including 129 of 144 September and October European matches. The remaining games had partial coverage. There were 39,957 unknown-role player rows. Inactive historical players remain in the file. No retirement, settlement or instrument eligibility filter is applied. Individual event coverage within sparse rows, goalkeeper exposure, role fallback, late corrections and missing fixtures need review before production.
