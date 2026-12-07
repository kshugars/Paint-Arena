# INDEPENDENT_DESIGN.md — Agent "Ledger"

## (a) Architecture conceived BEFORE implementation (from the rules only)

Written after reading only the simulation and engine modules, before any agent code existed.

**Observations from the rules**
1. Energy is spent only on bids. Energy, kills, respawn and ability tracks are each paid out at rounds 4, 6 and 8 by *rank* (4 → [3]; 6 → [4,1]; 8 → [5,2,1]; ties split, floor). Four tracks × 16 rank points is a large, publicly visible pool.
2. Opponents' track values are public, so the *marginal* value of +1 kill, +1 ability, −1 respawn, or +1 energy can be computed exactly against the field's current standings.
3. The engine recomputes movement paths and shot targets at execution time (planned `path` / `target_*` fields are advisory). The real decisions are therefore: which cards, on which units, in which order, and what to bid.
4. A Move card always moves the full length (engine takes the longest path), so giving a Move card to a unit standing on an active scoring cell makes it leave. A unit whose first action is consumed by respawning wastes whatever card it was given.
5. `SHOOT` has zero dice at adjacency (automatic hit); grenades can be placed 4 away and reach 3 beyond the token, so a thrower can stay outside its own blast.

**Strategic hypothesis:** an *accountant* that prices every resource (energy, kills, abilities, unit survival) by marginal special-track rank points at the upcoming checkpoints, buys cards at the cheapest legal printed bid, avoids unnecessary exposure, and attacks only when the expected value beats the retaliation risk. A small number of well-protected, correctly timed actions should beat frantic spending.

**Components**
- *Ledger valuation* (`_checkpoint_value`): smoothed expected rank points for a track at all remaining checkpoints, with projected opponent values and uncertainty that grows with distance. Gives ve (VP per energy), vk (per kill), vab (per ability), vr (per respawn point lost).
- *Bidder*: for each slot, minimal legal printed bid; utility = marginal card value over the replacement card in the player's standard deck + small slot-order value − ledger cost of the energy. Picks the best slot.
- *Planner*: stochastic hill-climbing (local, seeded RNG) over ordered (card, unit) sequences, scored by a forward model of own units (predicted engine movement, expected shots, grenades with friendly-fire accounting, energy, abilities, flags, respawn waste) plus an end-of-round board value (scoring cells, staging for next rounds, exposure risk × unit loss value).
- *Modes* (accrue / contest / guard / scramble) scale aggression and risk weights from the point gap and round.

## (b) Files inspected
- `source/paint_arena_sim_v16.py` (rules)
- `source/paint_arena_engine_v19.py` (phases, bidding, planning, execution)
- `source/keep_board_setup_v14.json`, `source/bloom_board_setup_v1.json` (headers/format only)

## (c) Independence confirmation
I did **not** open or read `paint_arena_competitive_v24` … `v29`, nor `paint_arena_ai_v16.py`, nor any validation/diagnostic/benchmark report or result file describing existing AI behavior. I listed the archive contents (file names only). For the head-to-head smoke test the opponents are imported and *called* through the same public function names; I only introspected callable names/signatures (no source reading). No decision logic, constants, or profiles were copied or adapted. Note: `engine.py` itself contains a default movement chooser; I do not call or reuse it — my movement prediction is my own model.

## (d) Third-party code
None. Python standard library only (`collections`, `zlib`, `random`, `time`, `json`).
