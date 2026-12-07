# Paint Arena v2.9 — decision-quality audit

## Scope

Five complete four-player, eight-round games with unchanged v2.9; seeds 20261486–20261490. Profile seating was rotated across Aggressive, Strategic, and two Balanced players. This is an observational audit; no AI decisions, rules, weights, or randomness were changed.

## Coverage

- Complete games: 5
- Player-round plans: 160
- Planned action evaluations: 1120
- Card/unit evaluations: 4020
- Mean game runtime: 10.405 seconds

## Low-value action indicators

- Actions with stateful estimated value at or below 0.05: **82 / 1120** (7.3%).
- Movement actions with no measured immediate position, shot, threat, objective-race, or energy effect: **10**.

These are flags, not proof of mistakes. Some low-value actions may be required filler because the player must assign a fixed number of action cards. Some may also have delayed or indirect value not captured by the trace.

## Low-value actions by profile

| Profile | Low-value actions | All actions | Rate |
|---|---:|---:|---:|
| Aggressive | 18 | 280 | 6.4% |
| Strategic | 25 | 280 | 8.9% |
| Balanced | 39 | 560 | 7.0% |

## Low-value actions by card

- WALK: 33
- RUN: 7
- STEP: 18
- SHOOT: 22
- MOVE_AND_SHOOT: 2

## Plan confidence indicators

Median gap between the best and second-best retained beam plans: **0.0251 utility**. 71 plans had a zero gap; 112 had a gap under 0.25. These are beam alternatives, not a full search of all possible plans.

## Interpretation and next step

The most useful next step is to inspect low-value selected actions and determine whether they are unavoidable filler, setup actions, or genuinely dominated decisions. The small median gap suggests many top beam plans are close in estimated utility, but the beam width is only four, so this is not proof that the AI has found the true best plan. Do not change action weights based on this pilot alone.

## Deliverables

- `v29_decision_audit_summary.json` — aggregate metrics
- `v29_decision_audit_plans.csv` — plan-level records
- `v29_decision_audit_actions.csv` — selected action state traces
- `v29_decision_audit_card_values.csv` — card/unit evaluations
- `v29_mixed_audit_seed_*.json` — complete raw diagnostics
