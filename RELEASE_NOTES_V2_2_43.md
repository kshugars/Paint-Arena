# Paint Arena v2.2.43

## Requested changes
- AI planning no longer changes the positions shown on the live board. The UI snapshot uses a frozen copy of all unit positions during the entire planning phase; simulated planner positions are never exposed to the board.
- Removed the pre-action movement-path preview that could make units appear to move before the action resolved.
- The acting unit's trimmed SquareTile and the selected card are shown together over the board for one second before action processing starts. The existing side execution-card display remains.
- Movement is now animated: the unit chit, ability ring, and target marker slide from the starting hex to the destination hex.
- Shooting dice rolls show three moving particles (teal, orange, and magenta) traveling along the shot line, with randomized spacing.
- Ability rings have a thicker stroke.
- Board barrel artwork is twice its previous displayed size.

## Validation
- Five focused v2.2.43 regression tests passed.
- Python compilation passed.
- Browser JavaScript syntax check passed.
- Local server returned HTTP 200 for the app page, barrel artwork, a card, a unit tile, and dice artwork.
- No card/tile artwork or gameplay rules were changed.
