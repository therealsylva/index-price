# December 12 RC4 reconciliation

The approved December 11 snapshot excluded Elche v Sevilla (0–0).
The correction starts from December 10 (29,619 matches), replays all
four Friday matches together, then applies all 21 Saturday matches
(4 England, 4 Spain, 3 Italy, 5 France, 5 Germany). Total 29,644.

The December 12 20:51 UTC Opta snapshot marked six games as playing.
Final FotMob match reports supplied the lineups and supported statistics
for Betis–Racing (5868162), Angers–Strasbourg (5803018), Brest–Troyes
(5803020), Le Havre–Le Mans (5803021), Nice–Lens (5803023) and
Como–Bologna (5749782). Player mappings used club and shirt history
with name checks and manual reconciliation. Two unused substitutes
without prior identities were omitted. Unsupported counters remain
unavailable. Reconcile against final Opta profiles when available.

All 21 scores were checked against the FotMob schedule. Continuous
and two-step replays using the same inputs produced byte-identical
index.csv, markets.csv and summary.json. Keep the mixed-source batch
and checkpoint private. The previous release remains immutable.
