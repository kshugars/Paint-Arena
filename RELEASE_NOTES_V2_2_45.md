# Paint Arena v2.2.45

## Bidding board alignment
All clickable value cells and card stacks receive the same board-specific translation:
- Bid Board 1 Front and Back: 1/4 block up, 1/2 block right.
- Bid Board 2 Front: 1/3 block up.
- Bid Board 2 Back: 1/4 block up, 1/2 block left.

## Main board visibility
The main board SVG remains rendered in all phases. When bidding begins, the bidding boards appear above it and the browser scrolls to the bidding board area. The main board remains below and visible on the same page.

## Human planning board
- Added Red, Blue, Green, White, Brown, and Tan planning board fronts from the supplied SkinnyBoard folder.
- Rotated the supplied artwork clockwise to landscape orientation.
- Removed 1/8 inch of bleed from every edge (300 DPI source; final images are 2999 × 1199 pixels).
- During a human planning prompt, the team planning board appears next to the main board.
- The board shows eight potential slots: four across the top row and four across the bottom row. Only the current action count is active.
- Clicking a unit square opens a picker containing that team's unit tiles.
- Clicking the card area above a top-row square or below a bottom-row square opens a picker of available hand and bid cards.
- Selected unit tiles and card images fill their corresponding board positions.
- AI players do not receive or display this planning interface.
- Existing action submission format, card-source handling, card availability checks, and maximum of two actions per unit are preserved.

## Preserved
- Existing game rules, AI planning logic, action ordering, and bidding rules are unchanged.
