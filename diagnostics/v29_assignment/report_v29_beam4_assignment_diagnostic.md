# Paint Arena v2.9 — beam-4 action-assignment diagnostic

## Scope and controls

- Five complete four-player, eight-round games; seeds 20261486–20261490
- Same mixed profile seating, seeds, v2.9 policy, and beam width 4 as the original audit
- No scoring, action-selection, auction, energy, or game-rule changes
- Added observation-only logging for every candidate card/unit continuation at each exact search prefix
- For selected shots, recorded legal target count and best target; for every candidate, recorded remaining cards and per-unit action counts

## Replay integrity

All five replays reproduced the original winner, standings, selected action sequences, and plan utilities exactly. The diagnostic instrumentation did not change AI behavior.

## Findings

### Shooting decisions

Across the five games, the planner selected 288 SHOOT/QUICK_SHOT assignments:

- **234** had at least one legal target
- **54** had no legal target in the planner's current state
- Of those 54 no-target assignments, **32** were actually respawn-related assignments: 29 received the respawn-ready priority value of 100, and 3 were explicitly logged as respawn placements. They are not evidence of the AI wasting a real shot.
- The remaining **22** were ordinary no-target shots with the -1.25 fallback value

For those 22 negative shots, the exact-prefix candidate log shows:
- **20/22** had no alternative card/unit continuation with a higher immediate value at that same search state
- Two had a higher raw immediate-value alternative, but each had a sequence-level explanation: one retained a shot after a prior move because the planner adds its move-then-shoot synergy bonus; the other used the weaker shot assignment to preserve a more valuable movement-card/unit assignment for the final action

This strongly suggests that negative shots are mostly a consequence of card/unit assignment constraints, not a failure to identify a legal target. The AI is required to assign its action cards, and each unit can receive at most two actions. When the remaining units are at their action limit or all available cards have poor values, a no-target shot can be the least-bad legal assignment.

### Low-value movement decisions

The original audit flagged **60** movement actions at utility <= 0.05. In the exact-prefix comparison:

- **52/60** had no higher immediate-value card/unit continuation at that search prefix
- **8/60** had at least one higher immediate-value continuation

A higher immediate value does not automatically mean the full plan should choose it: consuming that card or using that unit can make the remaining assignments worse. These eight are the best candidates for a deeper full-sequence comparison, but they are not yet proven mistakes.

## What this tells us

The earlier 82 low-value flags (60 movement + 22 ordinary shots) do not indicate 82 obvious AI errors. The shooting flags are largely explained by the assignment constraints, and most low-value movement actions also had no better immediate continuation available at their exact search prefix.

The more promising improvement target is therefore not a blanket penalty on weak actions. It is the **assignment planner itself**: improve how it compares complete card-to-unit assignments under the two-actions-per-unit restriction, while retaining beam width 4. Any change should be tested against the current v2.9 policy on matched seeds and should not alter the official v2.8 baseline.

## Recommendation

Do not change the AI yet. Next, inspect the eight low-value movement cases where a higher immediate-value candidate existed, and compare the complete remaining sequence for each. If those cases reveal a repeatable assignment blind spot, test a narrowly scoped assignment improvement. Keep beam width 4.

## Files

- `v29_selected_shot_assignment_audit.csv` — selected shots, target availability, and same-prefix alternatives
- `v29_selected_low_value_movement_audit.csv` — low-value movement choices and alternatives
- `v29_search_candidate_prefix_log.csv` — candidate card/unit continuations with exact prefix state
- `v29_shot_assignment_seed_*.json` — complete game and diagnostic logs
