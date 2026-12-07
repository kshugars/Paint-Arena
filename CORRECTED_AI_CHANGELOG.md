# Paint Arena — corrected AI probability build

## Scope
This is a new experimental AI build based on the uploaded v2.2.6 package. The original upload remains unchanged. Original versions of every modified source file are preserved in `original_sources/`.

## Probability correction
The game die has faces `NO`, `BLOCKED`, `BLOCKED`, `BLANK`, `BLANK`, `BLANK`. `NO` always misses; `BLOCKED` misses only when the target is behind cover. Therefore a hit requires every die to avoid applicable miss faces:

- Open target: `(5/6) ** dice`
- Behind cover: `(3/6) ** dice`
- Zero dice: automatic hit, probability `1.0`

The prior `1 - miss_probability ** dice` expression was not the complement of the correct failure event and materially overestimated hit probability.

## Corrected modules
- `source/paint_arena_ai_v16.py` — original seven personalities' shared shot/grenade evaluations.
- `source/paint_arena_competitive_v25.py` — calibrated competitive shot targeting and grenade valuation.
- `source/paint_arena_engine_v19.py` — automatic target ranking during shot execution (AI target choice only; die resolution unchanged).
- `source/paint_arena_external_agent_ledger.py` — two shot evaluation paths corrected; its grenade formula was already correct.
- `source/paint_arena_external_agent_TempoAnchor.py` — shot probability corrected.
- `source/paint_arena_external_agent_vanguard_tempo.py` — unchanged; already used the correct formulas.

No board geometry, card effects, dice faces, game rules, scoring schedule, or unit mechanics were changed.

## Validation
- Probability enumeration test checks the formula against the actual six-face die distribution for 1–4 dice, both cover states.
- Corrected probability known-value tests pass.
- External agent integration tests pass (5/5 test methods), including complete eight-round games on Keep and Bloom and bid/plan legality for 2–6 players.
- Independent-process deterministic replay with `PYTHONHASHSEED=0` produces byte-identical standings for the same fixture game.
- Four-player tournament uses a balanced cyclic block design: 30 lineups, each personality appears in 12 lineups, every pair meets in exactly four lineups, both boards, four color rotations. Each personality therefore has 96 game appearances.
