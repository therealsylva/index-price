# RC4 · SYN chart history

Five-minute OHLCV for the [37 listed markets](../../rc4/releases/2026-12-11/markets.csv) from 1 August 2025 through 11 December 2026 UTC. Each of the 15 clubs, 14 players and eight pairs has 143,424 bars. The [manifest](manifest.json) lists file sizes, SHA-256 digests and transition gaps.

![BAR SYN candles for the last eight hours of December 11](BAR.svg)

## Reading the files

Stream individual gzip files from prices/ without loading the entire archive. Pair filenames use a hyphen for the slash. Each row spans five minutes with an exclusive UTC close. Prices are integer millionths. Divide by 1,000,000 to display them. The nextMatchId field uses source fixture IDs inside 72 hours of kickoff, separated by a pipe for pairs. Empty sides indicate no nearby fixture in this snapshot. The regime is the market pressure model in effect.

SYN is constructed chart history. The volumeUsd series represents modeled activity and does not record fills, revenue or actual exchange turnover. Keep this archive separate from settlement, user balances, reported trading volume and live order data. No frontend or production settings change here.

## Reference timeline

The input tape starts at the latest available pre-August RC4 band for each base. It records the eight pair definitions and 1,772 fixture participations from 899 distinct games. Each game row gives kickoff in Unix seconds, fixture ID, symbol, team, post-game reference and bounds in micro-units, kickoff source and competition. Three zero values retain the previous post-match band for a listed squad member without a movement. The 1,753 updates use the approved RC4 movement reference, log change and evidence profile with the [RC4 limits function](../../rc4/run.py).

Kickoff sources by fixture are 514 [Football-Data](https://www.football-data.co.uk/data.php) domestic times converted from UK time, 211 [repository audits](../../updates/), 160 [FixtureDownload](https://fixturedownload.com/) European UTC times and 14 Opta local times converted by league. Historical schedule announcements and lineup publication times are unavailable. Treat the fixture context as a reconstruction.

The live band is ±12% from kickoff. The activation clock is a uniform assumption of kickoff plus 130 minutes, aligned to five minutes. It is not a record of final whistles or actual publication times. Late matches and extra time can differ. The generator applies the post-match values only at that modeled transition. No later result steers the preceding path.

## Price formation and checks

A seeded process uses correlated team and market shocks, persistent buying and selling pressure, local volatility, occasional impulses, mean reversion, session intensity and fixture proximity. Form affects the probability of a flag, range, compression or double reversal. Each candle includes the open and five synchronized intrabar samples. Pair prices are floored ratios at every sample. Each side inherits the wider percentage limit with outward rounding. Joint projection ensures that the base prices and their ratios remain admissible. A pair extreme need not equal a ratio of two independently timed leg extremes.

The 1,097 market-level opening gaps occur when a previous close in the linked set no longer fits the new constraints. The UTC grid has no missing bars. The last close is a market price and can differ from the final RC4 reference.

Run from this directory with the repository's DuckDB dependency to check the committed archive.

```sh
python3 verify.py
```

The verifier checks the roster, grid, OHLCV, full base band timeline, paired opening and closing ratios, inherited bands, transition gaps, final RC4 values and file hashes. For an independent rebuild, use a fresh directory and GNU C++17 with GCC 14.2, libstdc++ and GNU gzip. Other standard libraries can implement normal draws differently.

```sh
work=$(mktemp -d)
mkdir "$work/prices"
g++ -std=c++17 -O3 generate.cpp -o "$work/generate"
cp tape.txt "$work/"
(cd "$work" && ./generate < tape.txt && gzip -n6 prices/*.csv)
for file in prices/*.gz; do cmp "$file" "$work/$file" || exit 1; done
```
