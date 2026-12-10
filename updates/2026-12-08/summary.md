# Football index forward update — 2026-12-08T20:00:00.000000Z

This incremental calculation starts from the published state at 2026-11-26T00:00:00.000000Z and applies only completed, in-scope competitive matches declared by the batch manifest through 2026-12-08T20:00:00.000000Z. Earlier accepted state and movements remain cumulative. Friendlies are excluded by the frozen competition allow-list.

- Matches applied: **146** (146 Extended; 0 BASIC-partial where player-level Extended facts were unavailable)
- Extended player appearances resolved: **4011/4555** (88.1%)
- Clubs repriced: **154**
- Players repriced: **2330**
- Unmapped player appearances held (never identity-guessed): **544**

## Biggest club rises

| Entity | Old | New | Change | Matches |
|---|---:|---:|---:|---:|
| Sevilla FC | 866.593 | 936.717 | +8.09% | 2 |
| Villarreal CF | 1764.029 | 1904.469 | +7.96% | 3 |
| Bayer 04 Leverkusen | 3157.766 | 3400.594 | +7.69% | 3 |
| Rayo Vallecano de Madrid | 1731.864 | 1862.366 | +7.54% | 2 |
| FC Augsburg | 1005.018 | 1077.662 | +7.23% | 2 |
| Hull City | 1033.902 | 1107.948 | +7.16% | 3 |
| AS Monaco FC | 2666.468 | 2849.069 | +6.85% | 3 |
| Olympique de Marseille | 2426.185 | 2589.100 | +6.71% | 3 |
| AC Milan | 2068.175 | 2200.078 | +6.38% | 3 |
| 1. FSV Mainz 05 | 1342.905 | 1427.234 | +6.28% | 2 |

## Biggest club falls

| Entity | Old | New | Change | Matches |
|---|---:|---:|---:|---:|
| Real Sociedad de Fútbol | 1237.325 | 1163.709 | -5.95% | 4 |
| Real Club Celta de Vigo | 1202.591 | 1140.569 | -5.16% | 3 |
| SSC Napoli | 1763.815 | 1681.698 | -4.66% | 2 |
| Elche CF | 1005.102 | 961.318 | -4.36% | 2 |
| Getafe CF | 560.251 | 536.133 | -4.30% | 3 |
| Real Madrid CF | 7208.528 | 6921.897 | -3.98% | 3 |
| Malaga | 838.741 | 807.900 | -3.68% | 2 |
| FC Schalke 04 | 980.233 | 944.608 | -3.63% | 2 |
| Espérance Sportive Troyes Aube Champagne | 879.707 | 848.636 | -3.53% | 2 |
| RasenBallsport Leipzig | 2677.061 | 2584.778 | -3.45% | 2 |

## Biggest player rises

| Entity | Old | New | Change | Matches |
|---|---:|---:|---:|---:|
| Caoimhín Kelleher | 1181.805 | 1248.077 | +5.61% | 3 |
| Joan García | 1676.694 | 1769.713 | +5.55% | 3 |
| Christos Mandas | 1176.893 | 1242.064 | +5.54% | 2 |
| Arijanet Murić | 1563.462 | 1645.924 | +5.27% | 2 |
| Moisés Caicedo | 2233.811 | 2345.197 | +4.99% | 3 |
| Tarik Muharemović | 1207.752 | 1265.553 | +4.79% | 3 |
| Emil Audero | 1115.800 | 1165.898 | +4.49% | 2 |
| Pierre-Emile Højbjerg | 3501.246 | 3655.710 | +4.41% | 3 |
| Aleix García | 2984.519 | 3113.517 | +4.32% | 3 |
| Sadibou Sané | 1257.952 | 1311.379 | +4.25% | 3 |
| Yvon Mvogo | 1293.411 | 1348.006 | +4.22% | 2 |
| Stole Dimitrievski | 965.330 | 1005.818 | +4.19% | 2 |
| Arnaud Bodart | 982.551 | 1022.971 | +4.11% | 2 |
| Pape Gueye | 1514.659 | 1575.577 | +4.02% | 3 |
| Ángel Fortuño | 1165.982 | 1212.572 | +4.00% | 2 |

## Biggest player falls

| Entity | Old | New | Change | Matches |
|---|---:|---:|---:|---:|
| James Trafford | 1264.915 | 1220.685 | -3.50% | 3 |
| Michael Kayode | 884.790 | 859.412 | -2.87% | 3 |
| Zion Suzuki | 1146.888 | 1116.446 | -2.65% | 3 |
| Christian Mawissa | 1211.946 | 1180.691 | -2.58% | 3 |
| Justin Bijlow | 1384.055 | 1349.395 | -2.50% | 2 |
| Lucas Perri | 947.924 | 924.707 | -2.45% | 2 |
| Robin Risser | 891.404 | 870.363 | -2.36% | 2 |
| Anthony Lopes | 1537.808 | 1505.222 | -2.12% | 2 |
| Loris Karius | 1085.821 | 1062.822 | -2.12% | 2 |
| Johan Mojica | 924.542 | 905.446 | -2.07% | 2 |
| Rúnar Rúnarsson | 992.616 | 972.278 | -2.05% | 1 |
| Ryan Sessegnon | 952.156 | 933.047 | -2.01% | 3 |
| Antonio Rüdiger | 1465.292 | 1436.810 | -1.94% | 2 |
| Filip Jörgensen | 1626.218 | 1594.763 | -1.93% | 2 |
| Ionuț Radu | 1054.999 | 1035.424 | -1.86% | 3 |

## Method note

The update carries the saved reference, density, reliability, slow component state and seven-day cap ledger forward; applies RC3.1 Extended component/reference weights, calibrated response gains and contextual result probabilities; and does not replay or retune the sealed historical corpus. Existing frozen component cells supply robust baselines. Newly observed progression/delivery fields use a robust current-batch window fallback. The progressive-pass proxy is line-breaking passes plus passes into the final third because the source does not expose RC3.1 event flags directly. Player identities come from the sealed catalog and latest verified lineup assignments, with unresolved appearances held. The result model is initialized from relative saved club prices because the historical replay did not publish its separate latent result-rating state. This remains an auditable forward bridge into the canonical publication step.
