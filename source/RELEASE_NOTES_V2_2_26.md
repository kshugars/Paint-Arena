# Paint Arena v2.2.26 — canonical six-board gameplay geometry

## Core correction
- Replaced renderer-only board transforms with canonical feature coordinates in the six setup JSON files.
- The same axial coordinates now drive rendering, unit placement, movement, wall collision, barrel blocking, line of sight, and shooting.
- The web UI no longer maps walls, barrels, or starting spaces to alternate display-only coordinates.

## Board orientation integration
- Keep: approved coordinates unchanged.
- Bloom: approved horizontal obstacle reflection is now encoded in wall/barrel cell IDs.
- Whirl: approved horizontal reflection followed by 60° clockwise obstacle orientation is now encoded in wall/barrel cell IDs.
- Tree, Funnel, Spark: 60° counterclockwise orientation is encoded in obstacle, starting-space, and scoring cell IDs.
- Board 1 red scoring positions match the approved set: H022, H015, H021, H014, H008, H013, H007.
- Perimeter wall cell IDs and edge indices are transformed with their obstacles.

## Preserved
- Board artwork assets and artwork registration.
- Keep Revision 4 wall geometry.
- Approved barrel and wall shapes/counts per board.
- Round 7 scoring schedules: Keep/Bloom/Whirl Blue 5 VP, Green 4 VP; Tree/Funnel/Spark Blue 4 VP, Green 4 VP.
- Game rules, AI policy, bidding, action limits, and scoring rules.

## Validation
- `python -m compileall -q .` — passed.
- `python -m pytest -q` — 18 tests passed.
- Embedded browser JavaScript `node --check` — passed.
- Six-board visual overlay previews generated from the canonical setup JSON.
- Focused tests confirm wall edges block movement and shot lines, barrels block entry, and engine-loaded geometry matches setup data.

This release changes board setup geometry and UI coordinate handling; it does not change the game rules or AI policy.
