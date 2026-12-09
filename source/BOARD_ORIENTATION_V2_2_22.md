# Paint Arena v2.2.22 — Board orientation correction

## Changes
- Bloom obstacle artwork keeps the currently approved horizontal left/right correction.
- Bloom starting spaces now remain in the common Keep positions; starts and units are no longer mirrored with obstacles.
- Whirl obstacle artwork is horizontally mirrored left-to-right. This supersedes the previous 60-degree clockwise obstacle rotation.
- Whirl starting spaces remain identical to Keep.
- The transforms are presentation-only: gameplay board setup coordinates and movement rules are unchanged.
- The setup preview and live renderer now use obstacle-only transforms; cell/start/unit/action coordinates remain in the common gameplay orientation.
- Barrel positions are transformed with the obstacle layer. Barrel artwork is still a placeholder/visibility limitation; no user-provided barrel image asset was included.

## Validation
- All three boards' starting-space definitions compared: Bloom and Whirl match Keep exactly.
- Bloom obstacle coordinate map: 115 cells, bijective.
- Whirl 60-degree clockwise obstacle coordinate map: 115 cells, bijective.
- Existing obstacle counts preserved: Bloom 7 barrels / 12 walls; Whirl 12 barrels / 9 walls.
- Python compilation passed.
- Embedded browser JavaScript syntax check passed with Node.js.
- Added regression tests for shared starts and both obstacle transforms.
