# Paint Arena v2.2.44

Root-level web playtest application for Render.

## Start command
`python paint_arena_web_ui_v1.py`

Upload the contents of this folder directly to the GitHub repository root. Keep the app, engine/simulator modules, six board setup JSON files, board artwork, artwork geometry, and `game_assets` folder together.

## v2.2.44
- Adds the two illustrated bidding boards, with the correct front/back combination for 2–6 players.
- Bid-board art is rotated upright and trimmed by 1/8 inch on every side.
- Human players bid by clicking one of the 13 printed values directly on the board.
- AI bids appear one at a time, with a one-second pause between AI bids.
- Team logos mark the currently selected bid; bid cards are shown vertically beneath each slot.
- Shooting particles animate directly along the shot line.
- Movement slide animation is slower.
- Removes the one-second card/tile preview over the game board. The acting unit tile and card remain together in the right side of the board panel.
