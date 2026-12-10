# Paint Arena — clean Render deployment package (v2.2.26)

## What to upload

Upload the **contents** of `01_GITHUB_UPLOAD` to the root of the GitHub repository, replacing the existing files. It contains the complete `source/` folder and this README. Do not upload `02_FULL_PROJECT_ARCHIVE`.

## Render service settings
- Service: Web Service
- Runtime: Python
- Build command: `python -m compileall -q source`
- Start command: `python source/paint_arena_web_ui_v1.py`
- Instance: Free
- Root directory: leave blank (repository root)

Render supplies `PORT`; the app reads it automatically.

## Board geometry (v2.2.26)

The six board setup JSON files are now the single source of truth for both artwork and gameplay. Board-specific transforms are applied once to feature cell IDs in setup data, not at render time. The engine and UI therefore use identical coordinates for units, starting spaces, scoring, walls, barrels, movement, collision, line of sight, and shooting.

See `source/CANONICAL_GEOMETRY_V2_2_26.md` and `source/BOARD_ORIENTATION_V2_2_26.md`.

## Validation

Run from `source/`:

```bash
python -m compileall -q .
python -m pytest -q
```

The package also includes six visual verification overlays under `verification_previews/`.

For a future release, upload the new `source/` folder to the same repository location, replacing files with matching names. Commit the upload; Render should redeploy automatically if auto-deploy is enabled.

## v2.2.28 obstacle appearance adjustment

See `BOARD_OBSTACLE_VISUAL_SCALE_V2_2_28.md`. This changes display only; gameplay geometry is unchanged.

## v2.2.28 obstacle appearance adjustment

See `BOARD_OBSTACLE_VISUAL_SCALE_V2_2_28.md`. This changes display only; gameplay geometry is unchanged.


## v2.2.29 Spark perimeter-wall visual fix

The live gameplay renderer applies a Spark-only edge-index display correction to the three perimeter wall segments. Canonical geometry and gameplay are unchanged. See `RELEASE_NOTES_V2_2_29.md`.


## v2.2.31 Live Track Markers

The live game board now shows each player's current Energy, Kill, Respawn, and Ability track position using a team-colored marker. Both board artworks share the same track coordinate map.


## v2.2.32
Live track markers are larger and aligned to the printed tracks. Orange is brown, Yellow is tan, and the small S badges have been removed from starting spaces; their colored outlines remain.
