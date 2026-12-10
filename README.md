# Paint Arena v2.2.49

Root-level web playtest application for Render.

## Render start command
`python paint_arena_web_ui_v1.py`

Upload the contents of this folder directly to the GitHub repository root.

## v2.2.49 changes
- Fixes human respawn placement: the nested execution callback now uses its bound game instance rather than an undefined `self` reference.
- Human respawn spaces are highlighted directly on the main board and can be selected by clicking the highlighted hex, just like movement destinations. The existing prompt buttons remain as an accessible fallback.
- Legal movement destinations and respawn spaces use high-contrast overlays that remain visible on scoring-space artwork.
- Shrinks the planning board to 76% width and reserves vertical space below the main board for the off-board card areas.
- Resizes card hit areas to a 12.3% board width × 48% board height footprint, preserving the card-to-tile scale relationship.
- Retains the last human-submitted planning board as a read-only view during execution.

No game rules, AI decision-making, bidding behavior, or action ordering were changed.
