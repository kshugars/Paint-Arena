# Paint Arena v2.2.39

## Respawn-zone positioning correction
- Repositioned all 30 full-size unit chits farther inward from the respawn zone's upper-right sloping edge.
- The six columns now use row-specific horizontal positions; right-side units move progressively inward in the upper rows.
- Tiles remain in five staggered rows and may overlap.
- The complete 119 × 119 pixel tile bounds fit within the red respawn area, including the upper-right corner.

## Scope
- No game rules, respawn selection behavior, board geometry, or AI behavior changed.
- Retains the v2.2.38 `unitSize` JavaScript scope fix.
