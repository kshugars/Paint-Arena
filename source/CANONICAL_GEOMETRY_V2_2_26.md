# Canonical board geometry — v2.2.26

## Single source of truth

Each board setup JSON is authoritative for all gameplay features. Cell axial coordinates (`q`, `r`) are the shared coordinate system used by:
- artwork registration and rendering;
- starting-space assignment and unit placement;
- wall collision and movement;
- barrel blocking;
- line of sight and shooting;
- scoring-space lookup;
- perimeter-wall collision and rendering.

The UI must not apply a second board-specific transform after loading the setup JSON. The game worker loads the same JSON through `paint_arena_sim_v16.load_keep_layout_json`, so the engine and renderer consume the same feature positions.

## Board-specific integration

| Board | Feature coordinates stored in setup JSON |
|---|---|
| Keep | Approved coordinates unchanged |
| Bloom | Obstacles stored after approved horizontal reflection; starts and scoring remain Keep-aligned |
| Whirl | Obstacles stored after approved horizontal reflection and 60° clockwise rotation; starts and scoring remain Keep-aligned |
| Tree | Obstacles, starting spaces, and scoring spaces stored 60° counterclockwise |
| Funnel | Obstacles, starting spaces, and scoring spaces stored 60° counterclockwise |
| Spark | Obstacles, starting spaces, and scoring spaces stored 60° counterclockwise, including perimeter edges |

The transformations are applied once to cell IDs in the setup files. Cell IDs and their registered artwork pixel centers remain unchanged; the feature IDs are reassigned to the destination cells. This preserves the artwork lattice while making the setup JSON's axial positions authoritative.

## Important maintenance rule

Do not reintroduce `build_obstacle_coordinate_map` or `build_starting_coordinate_map` into the runtime renderer. Those functions remain in `paint_arena_horizontal_mirror.py` only as legacy migration/audit helpers and are not used by gameplay or rendering.

When a board feature moves, update the relevant setup JSON and tests together. Do not compensate with a renderer-only transform or a separate collision/line-of-sight patch.
