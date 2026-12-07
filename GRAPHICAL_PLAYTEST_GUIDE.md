# Paint Arena Human Playtest v2.2

## Included
- Browser-based human playtest UI (carried forward from graphical v2.1).
- Select either **Keep** or **Bloom** before starting a game.
- 2–6 players, configurable team colors, human or AI seats, and seven AI personalities.
- Corrected shared AI/engine modules from the latest Keep symmetry-correction package: home-relative movement planning and execution tie-breaking, home-relative starting unit numbering, symmetrical respawn placement, and stable player-order/target tie-breaking.
- Interactive bidding, card-to-unit planning, movement path selection, shot target selection, grenade placement, and action-by-action execution controls.
- Starting-space overlay, AI plan overlay, movement preview, and event log from v2.1.

## Run (Windows)
1. Extract the ZIP.
2. Open `PaintArena_AI_Consolidated`.
3. Double-click `START_PAINT_ARENA_UI.bat`.
4. Select Keep or Bloom, player count, colors, controllers, and AI personalities; then start.

Requires Python 3.10+ and no third-party packages. Keep all files in `source/` together.

## Important validation note
The corrected engine's symmetry regression suite was run on Keep. This package loads both Keep and Bloom layouts and shares the corrected engine code, but Bloom-specific symmetry regression has not yet been completed. Treat this as the combined human-test app, not a claim that every board has had a full regression pass.


## v2.2.3 usability updates

See `CHANGELOG_HUMAN_PLAYTEST_v2_2_3.md` for the latest movement-distance enforcement, larger unit markers, execution scroll stabilization, grenade landing preview, preserved action timing/notifications, round and game summaries, and the eight-round scoring schedule panel.
