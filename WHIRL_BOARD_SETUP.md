# Whirl Board Setup

Whirl is added as a third selectable board in the human playtest application.

## Shared board geometry

Whirl reuses Keep/Bloom's exact 115 playable spaces, six starting zones (30 starting spaces), and scoring-space colors/locations. Only the barrel and wall obstacles differ.

## User-confirmed Whirl obstacle counts

- 12 barrels
- 6 Z-shaped walls (3 edges each)
- 3 backwards-Z-shaped walls (3 edges each)
- Threefold radial symmetry: each seed pattern is repeated at 120-degree intervals

## Supplied seed coordinates

Barrels: `H049`, `H042`, `H035`, `H018`

Z wall pattern 1:
- `H055-H060`
- `H055-H061`
- `H061-H056`

Z wall pattern 2:
- `H025-H017`
- `H017-H018`
- `H018-H011`

Backwards-Z wall pattern 1:
- `H032-H023`
- `H032-H024`
- `H024-H033`

The setup generator applies 120-degree axial-coordinate rotations to each seed pattern. The resulting inventory is 12 unique barrel spaces, 6 Z walls, 3 backwards-Z walls, and 27 unique wall edges.

## Generated obstacle positions

Barrels: `H049`, `H037`, `H009`, `H042`, `H045`, `H008`, `H035`, `H057`, `H001`, `H018`, `H059`, `H012`.

The full rotated wall-edge list is stored in `source/whirl_board_setup_v1.json`.

## Validation

`source/test_whirl_board_setup.py` checks:

1. Shared board geometry, starting spaces, and scoring spaces match Keep exactly.
2. The obstacle counts and three-edge wall structure are correct.
3. Barrels and wall edges are invariant under 120-degree and 240-degree rotations.
4. No wall edge or barrel position is duplicated.

The test suite passes 3/3. The Python source files compile, the embedded browser JavaScript passes `node --check`, and a three-player Whirl game initializes successfully using the actual game engine.

Whirl is marked **recommended for 3 players** in the setup selector. The existing 2–6 player setup choices remain available; no additional player-count restriction was introduced.
