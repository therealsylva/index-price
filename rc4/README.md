# RC4 football replay · research candidate 1

**Hold for calibration.** The first run produced excessive long-run appreciation. Production references and publication pointers stay on RC3.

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

The statistical score blends 65% cohort and 35% contextual standardized deviation. The result score uses realized minus expected utility with a provisional ±0.12 decisive-result adjustment. Results carry 65% for clubs and 15% for players. A common nonlinear curve converts combined quality to log returns, capped at 6% for clubs and 8% for players. A seven-calendar-day net limiter restricts further moves to available headroom. Clubs retain the 500 floor. Candidate bands reuse the v3 reserve without density variation and constrain the counter-side for club moves of at least 2%. These are research settings only.

## First run findings

The input supplied 29,622 distinct matches from 5 August 2014 through 11 December 2026. The replay covered 612 clubs and 24,069 players. Of 928,471 movement rows, none broke continuity or exceeded the single-match cap. All final prices matched the last movement and lay within their bands.

The maximum club reference was 1,783,829.97 for Real Madrid. Its mean log return was +1.206% across 621 matches. Mbappé averaged +1.097% over 432 appearances and Haaland +0.805% over 280. The ratio expanded to about 12.0. Only 31 movements hit the cap, all player movements. Ordinary sustained growth needs calibration before any activation.

The raw fixture list has gaps, including 370 EPL games in 2017/18. A full profile here requires at least 11 active players on each side and recorded event evidence for each active player. 23,420 games passed, including 129 of 144 September and October European matches. The remaining games had partial coverage. There were 39,957 unknown-role player rows. Inactive historical players remain in the file. No retirement, settlement or instrument eligibility filter is applied. Individual event coverage within sparse rows, goalkeeper exposure, role fallback, late corrections and missing fixtures need review before production.
