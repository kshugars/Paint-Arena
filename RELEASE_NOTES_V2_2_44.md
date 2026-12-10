# Paint Arena v2.2.44

## Execution display
- Shot particles animate their x/y coordinates from shooter to target, so their path follows the displayed shot line rather than being displaced by an SVG motion transform.
- Movement slide duration increased from 0.72 seconds to 1.35 seconds.
- Removed the extra one-second card/unit preview drawn over the game board.
- The acting unit tile and action card are kept together in the narrow panel to the right of the board, inside the same board panel.

## Bidding boards
- Added all four supplied skinny-board images: Board 1 Front/Back and Board 2 Front/Back.
- Rotated the supplied sideways artwork clockwise into landscape orientation.
- Trimmed 1/8 inch from each edge. Original art is 4.25 × 10.25 inches at 300 DPI including bleed; the resulting display files are 2999 × 1199 pixels (approximately 9.997 × 3.997 inches).
- Player-count face selection:
  - 2 players: Board 1 Back (2 slots); no Board 2.
  - 3 players: Board 1 Back + Board 2 Back (2 + 1 slots).
  - 4 players: Board 1 Front + Board 2 Back (3 + 1 slots).
  - 5 players: Board 1 Back + Board 2 Front (2 + 3 slots).
  - 6 players: Board 1 Front + Board 2 Front (3 + 3 slots).
- All 13 printed bid values are direct click targets for human bidders.
- Team logos mark each current bid. Slot cards are displayed vertically beneath their matching bid grid, extending below the printed board area.
- AI bids are revealed in order with a one-second pause after each AI bid.

## Preserved
- Existing bidding rules, slot capacities, card deck, outbid behavior, and bid-energy validation are unchanged.
- Gameplay rules and AI bidding strategy are unchanged.
