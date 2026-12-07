# External Agent Integration Validation — Paint Arena v2.2.6

Date: 2026-12-06  
Engine target: the uploaded Paint Arena Human Playtest v2.2.5 package.

## Agent names and provenance

- **Ledger (Claude)** — checkpoint-rank valuation and risk-aware action planning.
- **TempoAnchor (Grok)** — initiative-first positional control.
- **Vanguard Tempo (Gemini)** — tempo/horizon-aware action planning.

The parenthetical labels are preserved in the setup dropdown, player status panel, and saved game logs. The submitted source files and supporting documents are retained under `external_agents/Claude/` and `external_agents/Grok/`. Gemini's existing integration remains under `source/`.

## Supplied test suites

| Agent | Supplied tests | Result | Notes |
|---|---:|---:|---|
| Ledger (Claude) | 9 | **9/9 passed** | Includes seven complete eight-round games against the engine's simple baseline, bid/plan legality, determinism, and no-rule-mutation checks. |
| TempoAnchor (Grok) | 7 | **7/7 passed** | Includes one complete eight-round smoke game against the simple baseline, bid/plan legality, deterministic bidding, and interface checks. |
| Vanguard Tempo (Gemini) | 5 | **5/5 passed** | Includes both boards at 2–6 players, two complete eight-round games, mixed-seat behavior, and install/uninstall checks. |

These results were rerun against the v2.2.5 engine source. Grok's supplied tests are narrower than Claude's and Gemini's; the expanded package tests below cover that gap.

## Expanded integration suite

`source/test_external_agents_integration.py` — **5/5 test methods passed**.

Coverage:

1. All three agents import and expose their required public decision interfaces.
2. Bid and plan legality on both Keep and Bloom, at every player count from 2 through 6.
3. Six complete eight-round games: each independent agent playing all seats on Keep and Bloom at four players.
4. Two complete eight-round mixed games: all three independent agents in the same game alongside a built-in baseline AI, once on each board.
5. UI setup and status integration exposes the three provenance labels.

Additional live worker test: the graphical playtest's actual `game_worker` completed an eight-round four-player Keep game with Ledger (Claude), TempoAnchor (Grok), Vanguard Tempo (Gemini), and the existing Aggressive profile together. The saved log is `validation/external_agents/ui_mixed_game_log.json`; it records all three agent labels and versions and a complete game. This exercised the playtest worker and logging path; it was not a manual browser click-through test.

## Preservation checks

The following 11 files are byte-for-byte identical to the v2.2.5 package:

- `paint_arena_competitive_v24.py` through `paint_arena_competitive_v29.py`
- `paint_arena_ai_v16.py`
- `paint_arena_engine_v19.py`
- `paint_arena_sim_v16.py`
- `keep_board_setup_v14.json`
- `bloom_board_setup_v1.json`

Thus, the seven existing AI personalities, engine rules, simulation rules, and board geometry were not modified for this integration. Only the playtest UI and package support files were extended to register and display the new agents.

All 23 Python files in the package compiled successfully. The embedded UI JavaScript passed `node --check`. The final ZIP was checked for archive integrity, and every file entry was checked against the updated SHA-256 manifest.

## What these tests establish — and what they do not

**Established:** the three agents import, make legal bids, generate engine-accepted legal plans, complete full games, coexist in mixed games, and can be selected and run through the graphical playtest worker. Their planning calls were checked for mutation of a game-state snapshot in the expanded tests; the supplied Claude suite also checks for broader rule/source mutation.

**Not established:** relative playing strength. The baseline opponents in the supplied tests are deliberately simple, and the all-agent tests establish execution rather than a ranking. No head-to-head tournament against the seven existing competitive personalities has been run yet. No manual browser interaction test was performed.

The next meaningful step is a controlled tournament with rotating seats, fixed seed sets, both boards, and enough games to distinguish strategy from seat/seed variance.
