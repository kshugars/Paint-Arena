# Paint Arena — All-Six-Board Verification (v2.2.25)

The app's Board setup selector previews all six boards against their supplied printed artwork.

| Board | Artwork | Obstacle display transform | Starting-space display transform |
|---|---|---|---|
| Keep | Board 2 | Keep orientation | Keep orientation |
| Bloom | Board 2 | Approved horizontal reflection | Keep orientation |
| Whirl | Board 2 | Current horizontal reflection, then 60° clockwise | Keep orientation |
| Tree | Board 1 | 60° counterclockwise | 60° counterclockwise |
| Funnel | Board 1 | 60° counterclockwise | 60° counterclockwise |
| Spark | Board 1 | 60° counterclockwise | 60° counterclockwise |

All six setup files retain the same team starting-space coordinates in gameplay space. The display maps do not mutate setup JSON, scoring locations, units, legal moves, or collision rules. Perimeter wall edges rotate with their obstacles.

## Inspection markers
- Barrels are shown with dark-brown numbered circles; the same barrel numbering is used in setup preview and live board.
- Scoring spaces have colored badges containing the cell ID (for example, the numeric portion of `H041`).
- Setup preview tooltips also identify scoring cells and barrel IDs.

## Round 7 scoring
Keep, Bloom, and Whirl retain Blue 5 VP / Green 4 VP. Tree, Funnel, and Spark retain their own schedule (Blue 4 VP / Green 4 VP in Round 7).

## Post-deployment check
1. Upload the contents of `01_GITHUB_UPLOAD` to the repository and let Render redeploy.
2. Inspect all six board choices in setup preview; verify barrel numbers, scoring badges, walls, and start-space arrangement.
3. Start a game on each board and verify the same markings appear in the live board.
4. Confirm gameplay still uses the unchanged coordinate system.
