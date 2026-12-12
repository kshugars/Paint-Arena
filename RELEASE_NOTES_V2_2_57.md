# Paint Arena v2.2.57 — AI Planning Diagnostics

This is a diagnostic release based on v2.2.56. It does not change game rules, AI evaluation settings, bidding policy, beam width, or action selection.

## Added
- Measures elapsed time for each AI player's planning operation.
- Distinguishes the calibrated v2.8 planner from external Ledger personality planners.
- Writes structured `[Paint Arena][PERF] AI_PLAN` records to the server console / Render logs, including round, player, team color, planner type, and elapsed seconds.
- Exposes the most recent 48 measurements in `/api/state` and displays the latest eight in the **AI planning diagnostics** panel.
- Clears measurements when a new game starts and ignores late measurements from cancelled game workers.

## Intentionally unchanged
- AI version 2.8 and beam 4 remain unchanged.
- No planning search limits or decision-quality reductions were introduced.
- Existing game rules, turn sequence, animations, and 250 ms browser polling interval remain unchanged. Polling will be evaluated after collecting measurements.

## Validation performed
- Python compilation for all Python files.
- Existing v2.2.49 through v2.2.56 focused regression scripts.
- New v2.2.57 diagnostics tests (metric recording, stale-worker rejection, bounded history, and snapshot exposure).
- Application command-line startup/help check.
- Embedded browser JavaScript syntax check and ZIP integrity check.

This release has not been deployed to or live-tested on Render. Upload the ZIP contents to the GitHub repository root and let Render deploy it.
