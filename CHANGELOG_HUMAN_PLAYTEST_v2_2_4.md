# Human Playtest v2.2.4

## Board readability
- Increased hex size so neighboring hexes meet edge-to-edge.
- Increased unit marker size and number-label size.
- Adjusted wall segments and starting-space outlines to the enlarged hex geometry.

## Action feedback
- Moved movement, shot, grenade, and general action alerts onto the relevant acting unit.
- Added a directional arrowhead to shot lines, pointing from shooter to target.
- Made shot MISS labels and grenade MISS labels red; hits remain green.
- Grenade impact marker remains visible at the selected landing hex.

## Game logs
- Each new game receives a unique timestamp-and-ID JSON filename, including board and player count.
- The same game's file is refreshed after each completed round, then marked complete at game end; a later game cannot overwrite it.
- Logs now include game ID, board, player count, UTC creation timestamp, and final unit positions, abilities, alive status, energy, and points.
- Logs are written under `playtest_logs/` in the application's working directory.

## Validation
- Python syntax compilation passed for the updated UI source.
- Embedded JavaScript passed `node --check`.
- Log serialization smoke test passed, including board/player metadata and final board state.
- Full interactive browser playthrough has not been verified in this build.
