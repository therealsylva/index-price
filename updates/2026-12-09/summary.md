# Football index forward update — 2026-12-09T00:00:00.000000Z

This incremental calculation starts from the published state at 2026-12-08T20:00:00.000000Z and applies only completed, in-scope competitive matches declared by the batch manifest through 2026-12-09T00:00:00.000000Z. Earlier accepted state and movements remain cumulative. Friendlies are excluded by the frozen competition allow-list.

- Matches applied: **7** (7 Extended; 0 BASIC-partial where player-level Extended facts were unavailable)
- Extended player appearances resolved: **193/214** (90.2%)
- Clubs repriced: **14**
- Players repriced: **193**
- Unmapped player appearances held (never identity-guessed): **21**

## Biggest club rises

| Entity | Old | New | Change | Matches |
|---|---:|---:|---:|---:|
| SK Slavia Praha | 867.158 | 915.002 | +5.52% | 1 |
| SSC Napoli | 1681.698 | 1724.919 | +2.57% | 1 |
| FC Barcelona | 6944.043 | 7059.779 | +1.67% | 1 |
| Aston Villa FC | 1525.802 | 1540.983 | +0.99% | 1 |
| Sporting Clube de Portugal | 1389.053 | 1391.996 | +0.21% | 1 |
| Galatasaray Spor Kulübü | 1607.783 | 1610.399 | +0.16% | 1 |
| RasenBallsport Leipzig | 2584.778 | 2586.170 | +0.05% | 1 |
| AEK Athens FC | 1193.489 | 1194.025 | +0.04% | 1 |
| Manchester United FC | 2126.591 | 2120.002 | -0.31% | 1 |
| Manchester City FC | 2702.565 | 2675.328 | -1.01% | 1 |

## Biggest club falls

| Entity | Old | New | Change | Matches |
|---|---:|---:|---:|---:|
| FC Bayern München | 8365.406 | 8032.072 | -3.98% | 1 |
| Club Brugge KV | 1527.452 | 1499.108 | -1.86% | 1 |
| AS Roma | 2441.232 | 2397.524 | -1.79% | 1 |
| Paris Saint-Germain FC | 6964.470 | 6865.471 | -1.42% | 1 |
| Manchester City FC | 2702.565 | 2675.328 | -1.01% | 1 |
| Manchester United FC | 2126.591 | 2120.002 | -0.31% | 1 |
| AEK Athens FC | 1193.489 | 1194.025 | +0.04% | 1 |
| RasenBallsport Leipzig | 2584.778 | 2586.170 | +0.05% | 1 |
| Galatasaray Spor Kulübü | 1607.783 | 1610.399 | +0.16% | 1 |
| Sporting Clube de Portugal | 1389.053 | 1391.996 | +0.21% | 1 |

## Biggest player rises

| Entity | Old | New | Change | Matches |
|---|---:|---:|---:|---:|
| Vanja Milinković-Savić | 821.029 | 837.169 | +1.97% | 1 |
| Vítinha | 4569.368 | 4653.708 | +1.85% | 1 |
| Senne Lammens | 770.197 | 783.542 | +1.73% | 1 |
| Michael Olise | 3486.254 | 3541.416 | +1.58% | 1 |
| Yunus Akgün | 1127.482 | 1144.892 | +1.54% | 1 |
| Billy Gilmour | 1498.311 | 1521.376 | +1.54% | 1 |
| Jakub Markovič | 1005.211 | 1020.195 | +1.49% | 1 |
| Matvey Safonov | 876.392 | 889.226 | +1.46% | 1 |
| Noussair Mazraoui | 1433.110 | 1453.986 | +1.46% | 1 |
| Brajan Gruda | 1290.189 | 1307.963 | +1.38% | 1 |
| Dani Olmo | 1951.831 | 1977.591 | +1.32% | 1 |
| Matthijs de Ligt | 1519.788 | 1539.771 | +1.31% | 1 |
| Ilya Zabarnyi | 1423.266 | 1441.889 | +1.31% | 1 |
| Răzvan Marin | 1147.218 | 1162.011 | +1.29% | 1 |
| Warren Zaïre-Emery | 1745.025 | 1767.367 | +1.28% | 1 |

## Biggest player falls

| Entity | Old | New | Change | Matches |
|---|---:|---:|---:|---:|
| Sven Ulreich | 997.163 | 981.940 | -1.53% | 1 |
| Giovanni Di Lorenzo | 791.954 | 780.541 | -1.44% | 1 |
| Matheus Nunes | 1447.971 | 1432.340 | -1.08% | 1 |
| Zion Suzuki | 1116.446 | 1104.748 | -1.05% | 1 |
| Leonardo Spinazzola | 944.707 | 934.843 | -1.04% | 1 |
| Victor Nilsson Lindelöf | 1296.882 | 1284.678 | -0.94% | 1 |
| Lazaros Rota | 1091.218 | 1081.463 | -0.89% | 1 |
| Roland Sallai | 1140.215 | 1131.993 | -0.72% | 1 |
| Uğurcan Çakır | 1026.648 | 1019.374 | -0.71% | 1 |
| Iván Fresneda | 965.738 | 959.222 | -0.67% | 1 |
| Dereck Kutesa | 1034.546 | 1027.934 | -0.64% | 1 |
| Diogo Dalot | 1708.869 | 1698.000 | -0.64% | 1 |
| Karim Adeyemi | 1420.263 | 1412.614 | -0.54% | 1 |
| Tomás Holeš | 1009.354 | 1004.125 | -0.52% | 1 |
| Ayden Heaven | 1065.915 | 1060.733 | -0.49% | 1 |

## Method note

The update carries the saved reference, density, reliability, slow component state and seven-day cap ledger forward; applies RC3.1 Extended component/reference weights, calibrated response gains and contextual result probabilities; and does not replay or retune the sealed historical corpus. Existing frozen component cells supply robust baselines. Newly observed progression/delivery fields use a verified prior-match population. The progressive-pass proxy is line-breaking passes plus passes into the final third because the source does not expose RC3.1 event flags directly. Player identities come from the sealed catalog and latest verified lineup assignments, with unresolved appearances held. The result model is initialized from relative saved club prices because the historical replay did not publish its separate latent result-rating state. This remains an auditable forward bridge into the canonical publication step.
