# Paint Arena Human Playtest v2.2.2

## Human playtest fixes

- Movement selections now enforce maximum legal distance for the selected movement card. Shorter paths are not offered when a longer legal path exists; applies to RUN, DIVE, WALK, STEP, and other movement cards.
- Increased unit marker size and number-label size for board readability.
- Prevented execution polling/render updates from changing the page's scroll position; disabled browser scroll anchoring in the game UI.
- Shot execution feedback is displayed for 1.5 seconds; grenade feedback is displayed for 2 seconds. Other actions retain a 1-second display interval.
- Grenade target hex is marked with a bright green circle.
- Every executed action receives a board notice, including REST/THINK and actions that produce no movement, shot, or grenade visual. The action notice includes player, card, unit, and event detail.
- Added a round-end scoring summary with each player's points gained that round and cumulative score. Continue/stop is handled from this summary.
- Added a game-end standings summary with final points and energy.
- Preserves the v2.2.1 planning refresh fix and Keep/Bloom selection.

## Validation

- Python source compilation passed.
- JavaScript syntax check passed with Node.js.
- Local HTTP root and `/api/state` smoke test passed.
- Interactive end-to-end browser playthrough has not been performed in this build environment.
