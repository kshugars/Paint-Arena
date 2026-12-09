# Paint Arena — clean Render deployment package (v2.2.25)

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

## Board orientation and inspection (v2.2.25)
- Whirl obstacles: 60° clockwise from its current mirrored position.
- Tree, Funnel, and Spark obstacles and starting-space overlays: 60° counterclockwise.
- Keep and Bloom retain their approved orientations.
- All six boards show numbered barrel markers and colored scoring-space badges labeled with cell IDs.
- These are display-only transforms; gameplay setup coordinates and rules are unchanged.

## Validation
Run from `source/`:

```bash
python -m compileall -q .
python -m unittest discover -v
```

For a future release, upload the new `source/` folder to the same repository location, replacing files with matching names. Commit the upload; Render should redeploy automatically if auto-deploy is enabled.
