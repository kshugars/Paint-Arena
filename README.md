# Paint Arena — clean Render deployment package (v2.2.21)

## What to upload

Upload the **contents** of `01_GITHUB_UPLOAD` to the root of your GitHub repository. It contains the complete `source/` folder and this README. Do not upload `02_FULL_PROJECT_ARCHIVE`.

The `source/` folder contains the Python modules imported by the web app and all six board JSON files. Keep the filenames unchanged: the Python modules import one another by these names, and the board loader expects the JSON filenames.

## Render service settings

- Service: Web Service
- Runtime: Python
- Build command: `python -m compileall -q source`
- Start command: `python source/paint_arena_web_ui_v1.py`
- Instance: Free
- Root directory: leave blank (repository root)

Render supplies `PORT`; the app reads it automatically.

## Updating later

For a future release, upload the new `source/` folder from the new package to the same repository location, replacing files with matching names. If a future release adds or removes files, follow that release's upload instructions. Commit the upload; Render should redeploy automatically if auto-deploy is enabled.

## Versioned filenames

The version suffixes in module names are currently part of the import structure (for example, `paint_arena_human_playtest_v1.py` imports `paint_arena_competitive_v28.py`). Do not rename them just to remove version numbers. We can simplify naming in a future coordinated refactor, but it is not required for deployment. The release version is recorded in the package folder and README rather than requiring every file to share one version number.


## Approved artwork-coordinate layer (Keep Revision 4)

The `source/artwork_geometry/` folder contains the user-approved Keep wall pixel geometry for the trimmed Board 2 artwork. It is separate from gameplay wall edges. The web app exposes it through:

`GET /api/artwork-geometry?board=keep&width=5400&height=5400`

The dimensions are the displayed trimmed-artwork dimensions (exclude bleed). The loader scales the pixel endpoints for other display sizes. Bloom and Whirl are intentionally not assigned Keep's wall coordinates; their artwork layouts need their own mapping and approval.

Run the artwork-layer checks with:

`python -m unittest discover -s source -p "test_artwork_geometry.py"`


## Printed board artwork integration (v2.2.20)

The game board now uses the supplied 2048x2048 WebP artwork as its SVG background. Board 1 is used for Spark, Funnel, and Tree; Board 2 is used for Keep, Bloom, and Whirl. Live game overlays are positioned using the 115-space artwork-center affine calibration. The artwork files are served from `/artwork/board1.webp` and `/artwork/board2.webp`.


## Horizontal artwork correction (v2.2.21)

Bloom and Whirl now apply their verified left/right mirror maps in both the setup preview and live board renderer. The transform is presentation-only: gameplay setup JSON, unit positions, legal-move coordinates, walls, and collision rules remain unchanged. Clicks and submitted moves continue to use the original gameplay coordinates. Keep, Spark, Funnel, and Tree are not mirrored.

Run the mirror checks with:

`python -m unittest discover -s source -p "test_horizontal_mirror.py"`
