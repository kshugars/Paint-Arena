# Paint Arena v2.2.48 release notes

## Bid board alignment
All adjustments are applied to both the clickable value grid and its corresponding card stack. One block is treated as 140 source-image pixels.

| Board | Slot | Adjustment |
|---|---:|---|
| Board 1 Front | 1 | 84 px left (3/5 block) |
| Board 1 Front | 2 | 28 px left (1/5 block) |
| Board 1 Front | 3 | unchanged |
| Board 2 Back | 1 | 28 px left (1/5 block) |
| Board 1 Back | 1 and 2 | 28 px down (1/5 block) |
| Board 2 Front | 1, 2, and 3 | 28 px down (1/5 block) |

The on-board Bid Board 1/2 front/back labels are removed.

## Planning board sizing and unused slots
- Unit tile images fill their complete tile boxes.
- All four tile columns move right by one-sixth of a tile-box width; card hit areas move with them.
- Card hit areas use the physical card aspect ratio (2.2 × 3.43) scaled from the 1.25-inch square unit tile. They touch the upper/lower edge of their corresponding tile box and extend beyond the planning board.
- Imported `NoChit` images for blue, brown, green, red, tan, and white were cropped by 1/8 inch (38 px per edge from 375 px source images) and resized to 300 × 300 WebP.
- Inactive tile slots are covered with NoChit 1, 2, and 3 in order, starting at the first unused action slot.

## Layout
- Main board stays visible in every phase.
- Bidding and planning artwork is shown in its own panel below the main board.
- The action-card panel remains to the right of the main board; round and game summaries use that same panel.
- New Game / Setup moves to the top bar. The board title, round counter, and action-execution banner above the board are removed.

## Round-summary timing
Scoring points are calculated before the round summary is presented, so the summary shows the correct totals. The engine does not clear the respawn zone, return respawn-ready units, discard bid cards, or advance the round marker until the user clicks OK. Those cleanup operations now happen after the summary acknowledgement.
