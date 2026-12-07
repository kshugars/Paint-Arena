# Paint Arena AI v2.8 vs corrected v2.9 — 50-seed matched benchmark

**Run date:** 2026-12-03  
**Status:** Completed; no AI code or game rules changed.

## Executive result

The fresh 50-seed comparison does **not** reproduce the earlier 20-seed v2.9 score advantage. On these 50 new matched seed pairs, v2.8 scored slightly higher on average. The difference is small relative to game-to-game variation, and the confidence interval includes zero. There is no evidence from this benchmark to promote v2.9.

| Metric | v2.8 | Corrected v2.9 | v2.9 minus v2.8 |
|---|---:|---:|---:|
| Mean points per player | 47.84 | 47.21 | **-0.63** |
| Mean ending energy | 9.445 | 8.980 | **-0.465** |

- 50 matched seed pairs; 100 complete games total.
- Seeds: 20261421–20261470.
- All 100 games completed all 8 rounds.
- Same seed, shuffled color order, and shuffled profile assignment within each pair.
- Profiles were balanced across seats over the seed set: one Aggressive, one Strategic, and two Balanced players per game.
- Zero failed runs, missing results, or pair-assignment mismatches.

## Score and rank outcomes

Across 200 matched player-seed comparisons:

- v2.9 scored more points in 93, fewer in 105, and tied in 2.
- Individual rank improved in 69, worsened in 68, and stayed the same in 63.
- The game winner changed in 29 of 50 pairs; it stayed the same in 21.
- Seat-level wins that switched away from v2.8's winner were exactly balanced by wins switching to v2.9's winner: 29 versus 29.

At the game-pair level, mean points-per-player difference was -0.63. The approximate 95% confidence interval, calculated across the 50 paired game-level differences, is **-2.27 to +1.01**. This is compatible with a small advantage for either version; it is not evidence of a reliable v2.9 improvement.

## Profile breakdown (exploratory only)

| Profile | Player-seed comparisons | Mean v2.9 point delta | Point up / down / tied | Rank improved / worsened / same |
|---|---:|---:|---:|---:|
| Aggressive | 50 | -3.94 | 19 / 30 / 1 | 13 / 22 / 15 |
| Strategic | 50 | +4.42 | 29 / 21 / 0 | 23 / 8 / 19 |
| Balanced | 100 | -1.50 | 45 / 54 / 1 | 33 / 38 / 29 |

These profile slices are exploratory. Do not tune or promote policy based on them alone.

## Interpretation and decision

1. The earlier 20-seed pilot reported a +1.84 point/player mean for corrected v2.9. This independent 50-seed sample instead reports -0.63.
2. Pooling the earlier 20-seed results with this 50-seed sample gives 280 matched player-seed comparisons across 70 pairs and a mean difference of only **+0.075 points/player** (136 improved, 141 declined, 3 tied). The apparent earlier advantage effectively disappears in the larger combined sample.
3. Rank movement is nearly even, and the fresh sample shows no win-conversion advantage for v2.9.

**Decision:** Keep v2.8 as the official baseline. Retain corrected v2.9 as an experimental branch for reference, but do not promote it. No further AI policy changes are recommended before human playtesting.

## Reproducibility and artifacts

- `run_benchmark.py`: one-game runner; launches one version per process to prevent v2.9's monkey-patches from contaminating v2.8 runs.
- `run_batch.py`: launches the 98 additional runs after the initial sanity-check pair.
- `analyze.py`: validates pairs and creates the summary tables.
- `results/v28_<seed>.json` and `results/v29_<seed>.json`: all 100 raw game results.
- `player_results.csv`: 200 matched player comparisons.
- `game_summary.csv`: 50 paired game summaries.
- `summary.json`: machine-readable aggregate results.

The benchmark compares unchanged v2.8 and corrected v2.9 source files from the consolidated package. It does not alter the official baseline, the experimental branch, the game engine, or any game rules.
