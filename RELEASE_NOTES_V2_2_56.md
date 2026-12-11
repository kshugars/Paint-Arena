# Paint Arena v2.2.56

## Instructions
- Restored the full numbered instruction book: pages 1–13.
- Rebuilt the pages from the original uploaded 2475 × 3075 source scans.
- Warmed and normalized the neutral grey paper stock on pages 2–11 so the book has a more consistent page background, while preserving dark text and colored diagrams.
- Optimized the pages as WebP while keeping the original page dimensions.

## Execution UI and animations
- Execution-order highlighting now follows the player whose action is currently executing, not the next player in the queue.
- Shot particles render directly over their shot line. The three colored particles begin together and progressively fan away from the line toward the target using stable per-shot offsets.
- Movement now animates before the engine commits the unit's new position, for human and AI players, over two seconds.
- Grenade visuals now play in this order: throw line, grenade flight, landed token, blast lines and moving particles, target markers, then one target's dice/result at a time. Eliminated units and their target markers disappear after their individual result.
- Grenade gameplay rules, blast resolution, dice, and scoring logic are unchanged; only the presentation sequence was changed.

## Layout and summaries
- Reduced the main board panel's padding and maximum width to remove excess surrounding space.
- Aligned the execution tile/card/dice column to the top edge of the board.
- Round summaries now sort by points earned in that round. Team banners in summaries are smaller.
- Enlarged board names and team logos in the startup selectors.
- Moved the smaller Game instructions button to the lower-right of the setup footer, aligned with the random-seed field.

## Validation
- Automated test suite: 43 passed.
- Python syntax compilation and embedded browser JavaScript syntax checks passed.
- All thirteen manual assets verified as 2475 × 3075 WebP images.
- No engine, AI, board setup, or gameplay rule modules were changed.
