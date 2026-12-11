# Paint Arena v2.2.53

Root-level web playtest application for Render.

## Render start command
`python paint_arena_web_ui_v1.py`

Upload the contents of this ZIP directly to the GitHub repository root.

## v2.2.53 fixes
- Fixed browser render crash caused by writing to the removed execution-card title element.
- Tightened setup screen spacing: team panels closer, selectors and arrows more compact.
- Removed the instructional paragraph above the bidding board.
- Tightened main, bidding, and planning board panel framing. The planning area gains vertical room for the card slots without widening.
- Standings are a single vertical column with complete, full-width team banners and no color-name label.
- After bidding, standings follow bidding-slot execution order. During execution, an arrow identifies the team whose action is currently resolving.

No game rules, AI strategy, scoring values, or board geometry were changed.
