# Paint Arena v2.2.68 — Exact Bid-Card Valuation Cache

## Performance change

The v2.8 bidding evaluator repeatedly calculates the greedy value of identical card multisets while comparing auction slots. This release memoizes those exact value-only calculations by game, player, round, profile, and sorted card multiset. Sorting the multiset preserves duplicate-card counts while recognizing permutations as the same input. The cache is cleared at the start of each game.

## Decision and rules preservation

- The greedy assignment algorithm, candidate ordering, card values, tie-breaking, and returned numerical values are unchanged.
- Only repeated evaluations of the same card multiset are reused.
- No bidding weights, AI personalities, search depth, beam width, candidate limits, or game rules are changed.

## Validation

- Three paired 2-player full-game comparisons and three paired 4-player comparisons returned identical complete result objects, including planning diagnostics and bid-decision logs.
- Local 2-player median performance was approximately 1.6% slower (effectively neutral); local 4-player median speedup was approximately 9.0%.
- Timings varied by seed; the benefit is concentrated in four-player games.
- Cache exactness test verifies permutation reuse and multiplicity distinction.
- Python compilation, full repository test suite, ZIP integrity, and manifest hashes checked for the release package.

## Scope and limitations

Timings are local single-process measurements and are not Render measurements. No Render deployment test was performed.
