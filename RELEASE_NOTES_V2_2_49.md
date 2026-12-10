# Paint Arena v2.2.49 Release Notes

## Respawn fix
The human respawn branch in `step_execute` was using `self.occupied()` even though the nested function receives the game instance as `this`. It now computes the occupied-space set through `this.occupied()` and passes that set to `place_respawned_unit`.

## Board-based respawn selection
The current respawn prompt's available starting positions are added to the board overlay. Those hexes receive a bright cyan fill, thick white border, and glow, and can be clicked to submit the selected position. The prompt's explicit buttons remain available as a fallback.

## High-contrast legal destinations
All legal destination hexes now receive a contrasting light fill and white outline, overriding the artwork's transparent scoring-space overlay styles. Respawn destinations use a distinct cyan treatment.

## Planning board during execution
The last human plan is saved in the bridge state and returned in `/api/state`. The planning board renderer displays that plan read-only during the execution phase. The panel is reduced to 76% width and shifted down with reserved top spacing so the full-size card hit areas do not overlap the main board. Card hit areas are sized to the card's 2.2 × 3.43 proportions relative to the square unit tile.

## Validation performed
- Python compilation and compileall passed.
- Embedded browser JavaScript passed `node --check`.
- Five new regression tests passed.
- Local HTTP smoke test passed for the main page, `/api/state`, planning-board artwork, and NoChit artwork.
- No full human game or live Render deployment was performed as part of this patch.
