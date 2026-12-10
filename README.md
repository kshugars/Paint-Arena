# Paint Arena v2.2.48

Root-level web playtest application for Render.

## Render start command
`python paint_arena_web_ui_v1.py`

Upload the contents of this folder directly to the GitHub repository root.

## v2.2.48 changes
- Refines the clickable bid-grid alignment by board and slot; removes printed board labels from the bid UI.
- Enlarges planning unit tiles to fill their boxes and shifts every unit/card column right by one-sixth of a tile width.
- Sizes planning card hit areas to the card's 2.2 × 3.43 proportion relative to the 1.25-inch unit tile; each area is adjacent to its tile and extends beyond the planning board edge.
- Adds all 18 team-specific NoChit images, trimmed 1/8 inch on every edge, to cover unused tile positions for 5-, 6-, and 7-action plans.
- Moves bidding and planning boards into separate panels below the always-visible main board.
- Moves New Game / Setup to the top application bar; removes the board title, round counter, and action-execution banner above the board.
- Displays round and game summaries beside the board in the action-card panel.
- Defers respawn-zone cleanup, bid cleanup, and round-marker advancement until the round-summary OK button is clicked.

No AI decision logic or bidding/game rules were otherwise changed.
