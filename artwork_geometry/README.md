# Artwork-coordinate layer — Revision 4

Keep wall pixel geometry is approved by the user and stored separately from gameplay board setup data.

## Files
- `artwork_geometry/keep_board2_wall_geometry_v4.json` — authoritative approved pixel endpoints.
- `artwork_geometry/keep_board2_wall_overlay_v4.png` — transparent visual overlay for the 5400×5400 trimmed Board 2 artwork.
- `paint_arena_artwork_geometry.py` — loader/scaler for artwork renderers.
- `test_artwork_geometry.py` — unit tests for counts, scaling, and unsupported boards.

## API
The web UI exposes:
`GET /api/artwork-geometry?board=keep&width=5400&height=5400`

`width` and `height` refer to the displayed **trimmed artwork**, excluding bleed. The response returns wall segments as start/end pixel coordinates scaled independently to those dimensions.

## Important separation
This is a visual artwork layer only. It does not alter `keep_board_setup_v14.json`, gameplay `edge_ids`, axial coordinates, collision, movement, or line-of-sight.

Only Keep currently has approved artwork-pixel endpoints. Board 2 is also used by Bloom and Whirl, but their wall layouts must be mapped and approved separately; this package deliberately does not copy Keep wall locations onto those boards.
