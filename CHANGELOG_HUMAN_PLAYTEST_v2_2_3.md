# Human Playtest v2.2.3 — usability and scoring visibility

Built from the user-supplied v2.2.2 package. The seven AI personalities, corrected shared engine, Keep/Bloom layouts, bidding, and planning-refresh fix are retained.

## Changes
- Movement prompts and the human movement resolver restrict choices to maximum-distance legal paths. Planning previews likewise show only maximum-distance routes; movement is not allowed to stop short when a longer legal route exists.
- Increased unit-disc size and unit-number typography for board readability.
- Removed the execution-phase scroll-position correction that could cause the page to jump. Added explicit scroll anchoring protection to the board viewport.
- Preserved the existing 1.5-second shot pause and 2-second grenade pause.
- Grenade selection now previews the chosen landing hex with a green circle; the executed grenade marker remains visible.
- Preserved board-level action notifications for movement, shots, grenades, and other actions, including actions that produce no movement or successful effect.
- Preserved end-of-round scoring summaries and the final game summary.
- Added a persistent Scoring Schedule panel listing all eight rounds, the scoring colors and printed VP values, plus special track awards. The current round is highlighted, including while the round summary is displayed.

## Validation
- Python compilation passed for all 11 source Python modules.
- JavaScript syntax check passed with Node.js.
- Input ZIP integrity check passed.
- A complete interactive browser playthrough was not verified in this build environment; please test the execution scrolling and the human grenade-selection flow in the app.
