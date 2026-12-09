# Board orientation — v2.2.26 canonical geometry

The approved artwork orientation is now represented directly in each board's setup JSON. No runtime display-only feature transform is used.

- Keep: no transform.
- Bloom: obstacle reflection encoded in wall and barrel cell IDs.
- Whirl: obstacle reflection plus 60° clockwise rotation encoded in wall and barrel cell IDs.
- Tree, Funnel, Spark: 60° counterclockwise transform encoded in walls, barrels, starting spaces, scoring spaces, and perimeter walls.

All six boards retain 115 playable cells. Setup JSON axial coordinates are used by the renderer and engine without a second transform.
