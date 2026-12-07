# Vanguard Tempo — Engine Integration

## What it is

Vanguard Tempo is an independent Paint Arena agent with five connected strategic ideas:

1. **Tempo & Horizon Context** — decisions account for round number, remaining scoring rounds, score gap, energy, and surviving units.
2. **Marginal initiative bidding** — slot order and card capacity are valued against the energy cost and future-round reserve.
3. **Pass-aware action sequencing** — actions whose value decays when opponents act first are scheduled earlier; flexible or bankable actions are sequenced later.
4. **Late-round energy taper** — energy reserves decline as the end of the eight-round game approaches.
5. **Attrition stabilization** — when a team has lost a large share of its units, the agent prioritizes safer positioning and recovery.

This is a new agent, not a modification of an existing profile. The existing competitive AI source files were not inspected, copied, wrapped, subclassed, or translated to create it.

## Actual engine contract

The adapter imports `paint_arena_engine_v19` and uses its `sim` module. It is built around the actual v2.2.4 interfaces:

- `engine.PaintArenaGame`
- `engine.PlannedAction(card, unit_number, target_player, target_unit_number, path, grenade_token, targets)`
- `game.bid_slots`, `game.bid_cards`, `game.action_count`, `game.round_index`
- `game.place_bid`, `game.plan`, `game.start_execution`, and `game.execute_round_actions`
- `game._available_shoot_targets`, `game._choose_move_path`, and `game._execute_action`
- `sim.PLAYER_ACTION_DECK`, `sim.BIDDING_DECK`, `sim.hex_distance`, `sim.hex_line`, and `sim.grenade_dice_for_target`
- `HexBoard.can_step`, `HexBoard.shooting_line`, `HexBoard.shot_blocked_by_wall_or_unit`, `HexBoard.cover_barrel`, `HexBoard.can_place_grenade`, and `HexBoard.grenade_wall_blocks`

The adapter does not guess alternate field names or use permissive legal-action fallbacks. It relies on the engine's existing shot-target enumerator for shot legality, and reorders only the candidates that the engine has already deemed legal. Movement paths are generated with `HexBoard.can_step`. Grenade tokens are checked with the engine's actual range and wall rules.

## Graphical playtest integration

1. Launch `START_PAINT_ARENA_UI.bat`.
2. Choose Keep or Bloom.
3. Set any player to AI.
4. Choose **Vanguard Tempo (Independent)** for that seat.
5. Other seats can use any of the existing personalities or Vanguard Tempo.
6. Start the game.

In mixed games, the adapter's live movement, target ordering, and grenade-token hooks are conditional on the selected Vanguard seats. Non-Vanguard seats continue through their previous engine/UI paths.

The module can also be used directly:

```python
import paint_arena_engine_v19 as engine
from paint_arena_external_agent_vanguard_tempo import VanguardTempo

agent = VanguardTempo()
agent.install(game, player_names={"Red"})  # optional seat restriction

# During the bidding phase:
slot_number, bid_value = agent.choose_bid_for_player(game, player)

# After bidding has been finalized:
actions = agent.submit_plan(game, player)

# After the game:
agent.uninstall(game)
```

`submit_plan` creates exactly `game.action_count` `PlannedAction` instances, uses no more than the available count of each card, and assigns no more than two actions to any unit.

## Deliberate limitations

- This is an integration milestone, not evidence that Vanguard Tempo is stronger than the seven established profiles.
- No tournament or statistically meaningful head-to-head comparison has been run.
- The browser UI's Python and embedded JavaScript pass syntax checks, but a full interactive browser playthrough with Vanguard selected has not yet been completed.
- The full-game tests use four players on Keep and Bloom; the 2–6 player matrix is covered by one-round engine integrations.
