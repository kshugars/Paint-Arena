# Paint Arena — clean Render deployment package (v2.2.17)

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
