# Paint Arena v2.2.50

## Shooting target selection
- Human regular-shooting and Quick Shot actions continue to use the existing interactive target-selection prompt; Quick Shot prompts separately for each of its two distinct targets.
- Candidate targets receive a dashed, high-contrast selection ring, not the target token.
- The target token appears only after that target has been selected for the shot.
- Target token size reduced to 50% of its previous rendered size.
- Grenade token size reduced to 50% of its previous rendered size.

## Board and app graphics
- Legal-space highlights use more transparent fills while retaining bright outlines.
- Wall artwork and the current turn-track square are orange on Bloom/Funnel, purple on Spark/Whirl, and teal on Tree/Keep.
- The app palette now emphasizes white, orange, teal, and purple.

## Startup screen
- Replaced the board dropdown with previous/next arrows above the board preview.
- Team selectors appear in the requested order: left column Blue, Red, White; right column Brown, Tan, Green.
- Team logos are displayed in the selectors.
- Player-count arrows cycle only through the player counts listed for the selected board.
- Team-combination arrows cycle through the user's exact table:
  - Bloom: 2, 3, 4, 5, 6 players
  - Spark: 3 players
  - Keep: 2, 3, 4 players
  - Funnel: 3, 5, 6 players
  - Whirl: 2, 3 players
  - Tree: 2 players

No game rules, AI strategy, scoring, or board geometry were changed.
