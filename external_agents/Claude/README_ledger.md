# Ledger — Paint Arena external agent

**Identity:** a checkpoint accountant. It prices every resource (energy, kills, abilities, unit survival) by its marginal special-track rank points at rounds 4/6/8 against the opponents' public track values, buys cards at the cheapest legal printed bid, and attacks only when expected value beats retaliation risk.

## Install / run
Put `paint_arena_external_agent_ledger.py` next to (or anywhere importable alongside) the supplied `source/` directory:
```bash
export PYTHONPATH=/path/to/PaintArena_AI_Consolidated/source:/path/to/this/folder
python -c "import paint_arena_external_agent_ledger as L; print(L.get_agent_diagnostics()['name'])"
PAINT_ARENA_SOURCE=/path/to/PaintArena_AI_Consolidated/source python test_ledger.py
```
Imports used: `paint_arena_engine_v19 as engine` (and `engine.sim`, so classes match the engine's own sim module). Standard library only.

## API
- `choose_bid_for_player(game, player, profile=None, current_player_slot=None)` → `(slot, bid)` or `None` (also `None` if the player already holds a slot, since the engine forbids a second token).
- `plan_actions_for_player(game, player, profile=None)` → list of `engine.PlannedAction`. Call after `finalize_bidding()` so slot cards are known.
- `get_agent_diagnostics()`, `get_last_decision()`, `get_decision_history()`, `configure(**kw)`.
- `profile` may be a dict overriding config keys (`seed`, `search_iterations`, `restarts`, `verbose`, `order_weight`); any other object is ignored.

## Behavior
1. **Marginal-rank pricing.** Energy/kill/ability/respawn values come from smoothed expected rank points at remaining checkpoints.
2. **Cheapest-legal-slot bidding.** For each slot it takes the minimal legal printed bid, scores *card gain over replacement* (vs. the worst card it would otherwise play) + a small slot-order value − ledger cost of the energy; usually bids 0–3. Accepts late slots for more cards.
3. **Planner.** Seeded hill-climbing over ordered (card, unit) sequences with a forward model: predicted engine movement (full-length rule), expected shots, grenades (token placed up to 4 away, friendly fire priced), energy, abilities, flags, wasted respawn actions, end-of-round scoring-cell value and exposure risk.
4. **Anchoring.** Units on active scoring cells tend to get stationary cards, since Move cards always move.
5. **Modes:** accrue (r≤3), contest, guard (leading by ≥6 from r5), scramble (trailing by ≥7 from r6) scale aggression and risk weights.

## Tests (executed in this environment, Python 3.12)
`python test_ledger.py` → **9/9 passed**: import/interface, bid legality (2–6 players, both boards, energy 0–32, occupied/outbid slots, engine accepts every bid), already-placed → None, plan legality (2–6 players × Keep/Bloom, engine accepts plans), 7 full 8-round games, determinism (two identical runs → identical results and decisions), seed-config legality, no-rule-mutation (game-state hash unchanged around each call; engine/sim source unchanged; banned-pattern scan), no stdout by default.

Extra, not a pass/fail test: 120 full games (2–6 players, both boards, every seat rotated) vs the engine's built-in `make_simple_plan` baseline with random legal bids: Ledger won 115/120, avg 89.0 pts vs 27.2. That baseline is deliberately weak, so this says only that the agent is functional — **not** how it compares with the competitive AIs.

**Not run:** head-to-head against the competitive AI lineage (v24–v29). Their call interface can't be learned without reading their source, which the brief forbids. Please run that in your harness. Planning cost ≈0.055 s per plan on this machine.

## Assumptions / open questions
- The engine **ignores** planned `path`, `target_*`, and `targets` and recomputes them at execution (`_execute_action`). They're filled in as advisory predictions only; the real decisions are card/unit/order/bid. If the final engine honors them, targeting could be improved.
- `current_player_slot` is unused (ambiguous in the brief).
- `choose_bid_for_player` assumes it is called only while the player has no token.
- Opponent positions are treated as static at planning time (discounted by 0.78); no opponent card modeling.
- Sneaky/Dodge/Accuracy visibility is read from public unit abilities.

## Known weaknesses
Low bids lose slot priority and expensive slots; no real opponent modeling or deception; static-opponent assumption; engine auto-movement can undo planned positioning; track forecasts use fixed growth rates; grenade/shot valuations are heuristic and untuned; no measured strength vs. strong AIs.
