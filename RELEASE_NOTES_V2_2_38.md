# Paint Arena v2.2.38

## Render browser error fix
- Moved the unit tile size calculation to renderBoard scope so the respawn-zone renderer can use it.
- Fixes the `ReferenceError: unitSize is not defined` thrown while rendering the board.

## Respawn-zone layout
- Kept all 30 full-size unit tiles in the red respawn zone.
- Spread the units out into five staggered rows instead of a single compressed cluster.
- The outer tile bounds are positioned inside the red area's orange outline; the top row was shifted down to keep its full tile edge inside the outline.
- Tiles may overlap one another.

## Gameplay
- No respawn selection rules or other game mechanics changed from v2.2.37.
