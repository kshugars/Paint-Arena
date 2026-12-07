# Paint Arena Human Playtest v2.2.6

Launch with `START_PAINT_ARENA_UI.bat`. Choose Keep, Bloom, or Whirl and configure 2–6 players. Whirl is recommended for 3 players. You can play against any combination of the seven existing AI personalities and the three independent agents, or run an all-AI spectator game.

## Independent agents

- **Ledger (Claude)** — checkpoint-rank valuation and risk-aware planning.
- **TempoAnchor (Grok)** — initiative-first positional control.
- **Vanguard Tempo (Gemini)** — tempo/horizon-aware action planning.

The author suffixes are shown in the setup dropdown, player panels, and saved game logs. Each agent can be assigned independently to a seat, including mixed games with the existing seven personalities.

Submitted source files and design notes are preserved under `external_agents/Claude/` and `external_agents/Grok/`. The Gemini adapter and integration tests remain under `source/`.

## Validation

See `EXTERNAL_AGENT_VALIDATION_v2_2_6.md` for supplied test-suite results, expanded legality checks, complete-game tests, mixed-agent games, UI-worker verification, and preservation checks. The expanded tests establish that all three agents function with the actual engine; they do not establish relative competitive strength. A head-to-head tournament remains the next step.

A complete eight-round mixed-agent game was run through the graphical playtest worker and its log is preserved in `validation/external_agents/ui_mixed_game_log.json`. The browser UI's embedded JavaScript was syntax-checked, but a manual browser click-through was not performed.

## Guides

- `HUMAN_PLAYTEST_GUIDE.md` — setup and controls.
- `GRAPHICAL_PLAYTEST_GUIDE.md` — graphical playtest workflow.
- `VANGUARD_TEMPO_INTEGRATION.md` — Gemini agent architecture and integration interface.

## Whirl board

See `WHIRL_BOARD_SETUP.md` for the user-supplied seed coordinates, threefold obstacle expansion, and validation results.
