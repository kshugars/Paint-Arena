# Paint Arena — All-Six-Board Verification (v2.2.26)

## Canonical gameplay/artwork geometry

The six board setup JSON files now contain the approved artwork orientation directly in their feature cell IDs. No runtime renderer-only transform is applied. The same axial coordinates drive the board image, unit starts, walls, barrels, movement, collision, line of sight, and shooting.

| Board | Artwork | Canonical feature orientation |
|---|---|---|
| Keep | Board 2 | Approved Keep orientation |
| Bloom | Board 2 | Approved horizontal obstacle reflection |
| Whirl | Board 2 | Approved horizontal obstacle reflection, then 60° clockwise |
| Tree | Board 1 | 60° counterclockwise for obstacles, starts, and scoring |
| Funnel | Board 1 | 60° counterclockwise for obstacles, starts, and scoring |
| Spark | Board 1 | 60° counterclockwise for obstacles, starts, and scoring; perimeter edges included |

All boards retain 115 playable cells and 30 starting spaces. Board 1 red scoring locations are H022, H015, H021, H014, H008, H013, and H007.

## Visual verification overlays

The `verification_previews/` folder contains a six-board contact sheet and individual overlays. They are generated from the same setup JSON files loaded by the engine. Markers show:
- team starting spaces;
- colored scoring spaces with cell IDs;
- numbered barrels;
- wall segments and perimeter walls.

## Round 7 scoring

- Keep, Bloom, Whirl: Blue 5 VP / Green 4 VP.
- Tree, Funnel, Spark: Blue 4 VP / Green 4 VP.

## Post-deployment check

1. Upload the contents of `01_GITHUB_UPLOAD` to the repository and let Render redeploy.
2. Inspect all six board choices in setup preview; verify barrel numbers, scoring badges, walls, and starting spaces.
3. Start a game on each board and verify units spawn on the displayed starting spaces.
4. Test movement across a wall edge and into a barrel space; both must be blocked.
5. Test a shot across a wall edge; it must be blocked by the same edge drawn on the board.
