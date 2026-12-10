# Paint Arena v2.2.36

## Display and turn-track changes
- Removed AI move-path previews before movement and suppressed AI step-review prompts. AI decisions and action execution remain unchanged.
- Respawn-zone unit chits now render at the same size as live board units, arranged in a compact overlapping 6-by-5 layout fully inside the red respawn area.
- Grenade-eliminated units remain visible at their last board positions while each grenade target's dice/result sequence is displayed, then move to the respawn zone.
- Increased ability-ring thickness.
- Removed the ability-color explanation strip above the board.
- Added a white highlight around the active turn-track circle, following the printed path: S/turn 1, left to turn 2, left to turn 3, then downward for turns 4–8. Printed circle values are not modified.

## Gameplay scope
- No AI policy, movement, shooting, grenade dice, scoring, or board geometry rules were changed.
- Grenade unit visibility hold is a display-only delay; engine elimination remains immediate and units become available in the normal round cleanup/respawn flow.
