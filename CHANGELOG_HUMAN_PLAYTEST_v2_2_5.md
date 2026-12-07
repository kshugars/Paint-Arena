# Human Playtest v2.2.5 — Independent Vanguard Tempo

## Independent AI integration
- Added `source/paint_arena_external_agent_vanguard_tempo.py`, a standalone agent adapter built against the actual `PaintArenaGame`, `PlannedAction`, `HexBoard`, `Player`, and `Unit` interfaces.
- Preserved the independent Vanguard Tempo design: Tempo & Horizon Context, marginal initiative bidding, pass-aware action sequencing, late-round energy taper, and attrition stabilization.
- Added an AI personality option, **Vanguard Tempo (Independent)**, to the graphical playtest setup.
- Added mixed-game routing so Vanguard-controlled seats use the new agent while the seven existing AI profiles continue through their existing paths.
- Live movement selection uses engine-valid paths; shot candidate selection preserves the engine's legal-target filter; grenade placement uses the engine's board range and wall rules and is refreshed at execution time.
- Uses actual action-card inventory, exact action-count requirements, and the two-actions-per-unit limit.

## Tests and validation
- Added `source/test_vanguard_tempo.py`.
- Passed 10 real one-round engine integrations: Keep and Bloom, each at 2, 3, 4, 5, and 6 players.
- Passed two complete eight-round, four-player games: one Keep and one Bloom.
- Passed mixed-seat hook regression confirming a non-Vanguard seat retains the engine's original movement policy.
- Passed action inventory, exact plan size, per-unit action cap, legal bidding, installation/uninstallation, and real-engine execution checks.
- Python syntax compilation passed for the new agent, tests, and updated UI.
- Embedded JavaScript passed `node --check`.
- The browser UI has not yet undergone a complete interactive playthrough with Vanguard selected.
- No head-to-head tournament against the seven existing AI personalities has been run; these tests verify integration and execution, not competitive strength.
