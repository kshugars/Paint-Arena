# Paint Arena fairness simulation

The revised schedule contains 126 symmetry-reduced configurations and 3,960 games at the full setting of 10 games per occupied starting position.

## Experiment design
- Every player uses the same Hard Tactician (hard_normal) personality, isolating starting-position effects from personality strength.
- Participating team colors occupy their matching home zones.
- First-player order rotates through seats.
- Each game records its seed and full configuration for reproducibility.
- Games use the app's game_worker, rules engine, and Hard AI integration.
- These benchmark games are not written to Supabase.

## Run it
After this workflow is merged into main, open Actions → Paint Arena fairness simulations → Run workflow and select the fairness-results branch.

First run a small test:
- games_per_player: 1
- config_id: KEEP-2P-01

This runs two games. Review results/config_KEEP-2P-01.jsonl on the fairness-results branch. Then run the full schedule with games_per_player=10 and leave config_id blank.

Four configurations run concurrently. The results are committed to the dedicated fairness-results branch, not main, so result commits do not trigger Render deployments. Rerun with resume enabled to skip completed seeds and retry missing or failed games.

## Output
- results/config_<CONFIG_ID>.jsonl: per-game seed, board, seats, first-player index, winner, standings, score breakdown, runtime, and Hard AI planning metrics.
- results/position_summary.csv: win rate, ties, and average points by board, player count, and team color.

The full experiment has 3,960 games. GitHub Actions usage on this private repository draws from the account's included compute allowance and may be billable beyond it. Begin with the small test.
