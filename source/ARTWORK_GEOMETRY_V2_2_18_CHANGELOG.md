# v2.2.18 — Approved Keep artwork geometry layer

- Added user-approved Keep Revision 4 wall pixel endpoints for trimmed Board 2 artwork.
- Added a reusable loader that scales endpoints to the displayed trimmed-artwork dimensions.
- Added `GET /api/artwork-geometry` to expose the separate visual layer to renderers.
- Kept gameplay axial coordinates and `edge_ids` unchanged.
- Added transparent overlay reference and focused unit tests.
- Bloom and Whirl are not populated with Keep wall coordinates; their artwork mappings remain separate follow-up work.
