# Paint Arena Hard AI fairness simulation

The revised schedule contains 126 symmetry-reduced configurations and 3,960 games at the full setting of 10 games per occupied starting position.

## Experiment design
- All six registered Hard AI personalities are included: Tactician, Executioner, Fortress, Conservator, Sentinel, and Blastmaster.
- Personalities rotate across the occupied seats from game to game. This prevents one personality from being permanently tied to a team color or starting position.
- First-player order also rotates through seats.
- Each game records its seed, the personality assigned to each team color, standings, scoring breakdown, runtime, and AI planning metrics.
- Games use the app's game_worker, rules engine, and Hard AI integration.
- These benchmark games are not written to Supabase.

The rotation is deterministic and reproducible. With 10 games per occupied starting position, every seat receives a near-even sample of all six personalities; six-player configurations receive exactly 10 games with each personality in each seat. The personality summary pools results by personality, board, and player count. The position summary continues to compare team colors/starting zones across all personalities.

## Run it
After this workflow is merged into main, open Actions → Paint Arena fairness simulations → Run workflow and select the fairness-results branch.

First run a small test:
- games_per_player: 1
- config_id: KEEP-2P-01

This runs two games and rotates the personality assignment between them. Review the per-game records and both summary CSVs on the fairness-results branch. Then run the full schedule with games_per_player=10 and leave config_id blank.

Four configurations run concurrently. The results are committed to the dedicated fairness-results branch, not main, so result commits do not trigger Render deployments. Rerun with resume enabled to skip completed seeds and retry missing or failed games.

## Output
- results/config_<CONFIG_ID>.jsonl: per-game seed, board, seats, first-player index, personality assigned to each team color, winner, standings, score breakdown, runtime, and Hard AI planning metrics.
- results/position_summary.csv: win rate, ties, and average points by board, player count, and team color.
- results/personality_summary.csv: win rate, ties, average points, and average finishing rank by Hard personality, board, and player count.

The full experiment has 3,960 games. GitHub Actions usage on this private repository draws from the account's included compute allowance and may be billable beyond it. Begin with the small test.
