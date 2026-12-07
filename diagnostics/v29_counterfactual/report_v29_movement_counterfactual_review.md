# Paint Arena v2.9 — beam-4 movement counterfactual review

## Scope

Reviewed the eight low-value movement assignments previously flagged across five unchanged v2.9 games (seeds 20261486–20261490). For each case, the highest-immediate-value alternative assignment at the exact selected-plan prefix was forced, then the remaining actions were searched using the same beam width of 4. The original AI policy, game rules, bidding, and official baseline were not changed.

The reported utility delta is the planner's internal heuristic utility, **not game points**. This is a diagnostic branch comparison, not a tournament or win-rate test. Where two alternatives tied for the best immediate value, only one was tested in this pass.

## Results

- 8 selected movement cases reviewed.
- 5 alternatives produced a lower complete-plan utility in the forced continuation.
- 2 alternatives tied the baseline complete-plan utility.
- 1 alternative produced a higher complete-plan utility (+4.68862 internal utility).

The one positive case was Yellow, Strategic, round 3, seed 20261489. The selected action was WALK with unit 4; the alternative was STEP with unit 4. Its isolated beam-4 continuation was 109.58434 versus the selected plan's 104.89572.

## Why the positive case was not selected

The alternative STEP branch was retained at depth 3 (rank 1 after sorting/deduplication). At the next depth, its best continuation candidate (WALK with unit 4) appeared near the top of the global expansion but was removed during successor-state deduplication. This is consistent with the planner merging different action sequences that reach the same successor state. The diagnostic does **not** yet establish that this is a correctness bug: if the states are equivalent for all future scoring, discarding one ordering is intentional. It does show that action-history equivalence deserves a focused check because the planner's move-then-shoot synergy bonus depends on prior assigned actions.

## Interpretation

The broad conclusion is that most low-value movement choices are not obvious mistakes. The planner's complete sequence usually justifies them, even when another action has a higher immediate score.

The one positive counterfactual is a useful lead, but it is only one example and uses the same approximate beam-4 continuation search. It does not establish that a change would improve actual game outcomes. The most promising next diagnostic is to audit the deduplication key: verify that two nodes considered equivalent by `(unit action counts, remaining cards, positions, abilities, energy, respawn state)` also have equivalent future scoring potential, including the move-then-shoot history bonus.

## Recommendation

Do not change beam width or action weights yet. Add a narrow equivalence test for duplicate states with different per-unit action histories. If they are truly equivalent, leave the deduplication logic alone. If not, extend the key only with the minimum history information needed to preserve future scoring differences, then test that isolated change on matched seeds.
