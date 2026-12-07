# Vanguard Tempo — Engine Integration Test Report

**Target package:** Paint Arena Human Playtest v2.2.4  
**Integration build:** v2.2.5  
**Date:** 2026-12-06  
**Agent version:** 1.0.0

## Test environment

Tests imported the actual `paint_arena_engine_v19.py` and `paint_arena_sim_v16.py` from the uploaded v2.2.4 package, loaded the actual Keep and Bloom board JSON layouts, constructed real `HexBoard`, `Player`, and `Unit` objects, and ran real `PaintArenaGame` phases.

No mock game objects were used for the round/game execution tests.

## Results

| Test | Result |
|---|---:|
| Engine-native bidding values and slot capacities for 2–6 players | PASS |
| Keep: one real round at each player count 2, 3, 4, 5, 6 | 5/5 PASS |
| Bloom: one real round at each player count 2, 3, 4, 5, 6 | 5/5 PASS |
| Full eight-round, four-player Keep game | PASS |
| Full eight-round, four-player Bloom game | PASS |
| Mixed-seat installation leaves non-Vanguard movement unchanged and completes a real mixed round | PASS |
| Agent install/uninstall restores original engine methods | PASS |
| Every submitted plan has exact engine action count | PASS |
| No card used more often than available | PASS |
| No unit assigned more than two actions | PASS |
| Real bidding, planning, execution, scoring, and cleanup | PASS |

Automated test suite: **5 test methods passed**, including 10 player-count/board subtests, a real mixed-agent round, and two complete eight-round games.

## Full-game smoke-test outcomes

These are integration smoke tests, not a competitive benchmark.

### Keep — seed 44000

| Player | Points | Energy | Kill track | Respawn track | Ability track |
|---|---:|---:|---:|---:|---:|
| Green | 63 | 32 | 4 | 30 | 1 |
| Yellow | 54 | 32 | 3 | 29 | 1 |
| Blue | 35 | 25 | 4 | 29 | 1 |
| Red | 27 | 29 | 2 | 27 | 1 |

Winner: Green.

### Bloom — seed 44001

| Player | Points | Energy | Kill track | Respawn track | Ability track |
|---|---:|---:|---:|---:|---:|
| Blue | 52 | 32 | 9 | 29 | 1 |
| Yellow | 49 | 32 | 2 | 29 | 2 |
| Red | 33 | 32 | 3 | 28 | 2 |
| Green | 16 | 29 | 1 | 27 | 0 |

Winner: Blue.

## Existing AI preservation

The seven existing competitive AI implementation files (`paint_arena_ai_v16.py` and `paint_arena_competitive_v24.py` through `_v29.py`) are byte-for-byte identical to their copies in the uploaded v2.2.4 ZIP. They were not modified as part of this integration.

## Code validation

- `paint_arena_external_agent_vanguard_tempo.py`: Python syntax compilation PASS.
- `test_vanguard_tempo.py`: Python syntax compilation PASS.
- `paint_arena_web_ui_v1.py`: Python syntax compilation PASS.
- Embedded browser JavaScript: `node --check` PASS.
- Uploaded v2.2.4 source archive integrity: PASS (`ZipFile.testzip()` returned `None`).

## Not tested / not claimed

- No head-to-head tournament against the seven existing AI personalities.
- No strength, win-rate, or balance conclusions.
- No full interactive browser playthrough with Vanguard selected.
- No multi-seed statistical analysis.
