# Paint Arena Human Playtest v2.2

## Start
- Windows: double-click `START_PAINT_ARENA_UI.bat`.
- Manual: open a terminal in `source/` and run `python paint_arena_web_ui_v1.py`.
- Requires Python 3.10+; no third-party packages are required.

## Game setup
Choose **Keep** or **Bloom**, 2–6 players, team colors, and human/AI control for each seat. AI seats can use Aggressive, Strategic, Balanced, Specialist, Defensive, Opportunistic, or Energy Efficient. You can run multiple human seats or an all-AI spectator game.

## Human controls
1. **Bidding:** choose a numbered slot and a legal printed bid. If outbid, you return to the auction and can bid again.
2. **Planning:** choose cards and assign them to units; each unit can receive at most two actions.
3. **Movement:** choose a currently legal path when the movement action resolves.
4. **Shooting:** select a legal target when prompted. The game does not allow skipping a required shot when legal targets exist.
5. **Grenades:** choose a legal token position within range.
6. **Execution:** disable auto-execution to step through one action at a time, or leave it enabled for automatic one-second action resolution.

The app retains the graphical board, starting-space markers and toggle, movement destination highlights, planning overlays, action visuals, standings, and event log.

## Engine and validation notes
This package integrates the corrected shared engine/AI source and all seven profiles. The symmetry regression suite was run on Keep. Both Keep and Bloom layout loading and human-game initialization were smoke-tested in this build. Bloom-specific symmetry regression remains outstanding, so this package does not claim a full Bloom regression pass.

Whirl uses the same board spaces and scoring spaces as Keep/Bloom, with its own obstacle layout. It is recommended for 3 players.


## Step-by-step execution visuals (v2.2.8)
During automatic execution, the UI pauses about one second between visible steps. Movement paths appear before units move; shots show the aim line, dice faces, and hit/miss; grenades show the landing space and resolve targets one at a time. Energy, ability, ability-modifier, and respawn messages appear in the action notice. Combined cards resolve their components in the order specified by the card.
