# Paint Arena v2.2.52

Root-level web playtest application for Render.

## Render start command
`python paint_arena_web_ui_v1.py`

Upload the contents of this ZIP directly to the GitHub repository root.

## v2.2.52 changes
- Setup team boxes are wider; team banners fill the top edge, switches sit beneath them, and the AI personality selector sits at the bottom.
- Board navigation is inside the preview arena and uses the same minimal arrow-selector style as player count and team combinations.
- Setup layout is more compact; Start Game is larger, with the random seed directly below it. Removed the "Ready for a new game" message.
- Planning-board panel now provides space around the artwork for the card slots; inactive planning slots remain fully visible during execution.
- Main board container is square and sized to the board rather than held open by a large minimum height.
- Shot and grenade dice display below the action card in the right-side panel, each with a thin black border, instead of appearing on the board.
- Secondary pickers, dropdowns, planning controls, and other previously dark UI surfaces use the light theme.
- Execution card/tile headings are removed.
- Team banners fill the top of standings and summary rows; VP totals and scoring breakdowns are placed underneath each banner.

No game rules, AI strategy, scoring values, or board geometry were changed.
