# Paint Arena v2.2.58 — Detailed AI Planning Diagnostics

This diagnostic release is based on v2.2.57. It does not change game rules, AI evaluation settings, bidding policy, beam width, search iterations, restarts, or action selection.

## Added for external Ledger personality planners
- Separate elapsed times for setup, context construction, world construction, candidate search, final selected-plan evaluation, and plan assembly.
- Number of unique candidate sequences evaluated and number of candidate-cache hits.
- Total time spent evaluating candidates and the slowest individual candidate evaluation.
- Fallback-use indicator when a planner error causes a legal fallback plan.

## Calibrated v2.8 planner
- Retains total planning time and records that its implementation is invoked as one wrapped call by this UI. No internal stages are inferred or fabricated.

## Display and logging
- Detailed measurements are attached to each of the latest 48 planning records and shown beneath the latest eight entries in the AI planning diagnostics panel.
- Existing Render console AI_PLAN records remain available; the detailed metrics are also present in the UI state.

## Intentionally unchanged
- AI version 2.8 and beam 4 remain unchanged.
- External planner search iterations (240) and restarts (3) remain unchanged.
- No planning search limits or decision-quality reductions were introduced.
- Game rules, turn sequence, animations, and 250 ms browser polling interval remain unchanged.

## Validation
- Python compilation for all Python files.
- Existing v2.2.49 through v2.2.57 focused regression scripts.
- New v2.2.58 diagnostics tests for detail propagation and instrumentation coverage.
- Embedded browser JavaScript syntax check and ZIP integrity check.

This release has not been deployed to or live-tested on Render. Upload the ZIP contents to the GitHub repository root and let Render deploy it.
