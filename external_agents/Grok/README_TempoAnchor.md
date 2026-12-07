# TempoAnchor — Paint Arena External Agent

## Agent identity

**Name:** TempoAnchor  

**One-sentence strategic identity:**  
Tempo-first positional controller that buys early initiative, converts it into scoring-space pressure, and spends residual energy on high-probability eliminations while keeping a formation-wide action distribution.

**Behavioural principles:**

1. Early bidding slots (especially slot 1) are valued highly because they grant first-action advantage in every execution pass.
2. Movement destinations are ranked by proximity to the next active scoring colours and by safety.
3. Shoot / Quick-Shot / Move-and-Shoot are taken only when estimated hit chance or target value is meaningful.
4. A soft energy floor proportional to remaining rounds is maintained; the floor is relaxed in the final two rounds.
5. Actions are spread across units; a single unit rarely receives both of its allowed actions unless the second action is clearly high-value.
6. Ability cards are accepted when energy cost is acceptable; they are not chased at the expense of tempo.

**What makes the architecture distinctive (self-contained claim):**  
The agent uses an explicit hand-crafted utility function that jointly optimises slot number, residual energy, and scoring-space geometry. It contains no profile dictionaries, inherited weight vectors, or opponent-modelling rollouts. Behaviour therefore arises solely from the design documented in `INDEPENDENT_DESIGN.md`.

**Situations that change strategy:**  
- Energy below the soft floor → bias toward STEP / REST and cheaper slots.  
- Final two rounds → higher willingness to spend energy and accept lower-probability shots.  
- Units already adjacent to high-value scoring spaces → bias toward Shoot / Flag.  
- Recently respawned or off-board units → prioritise re-entry movement.

**Known weaknesses:**  
- Pure 1-ply heuristic; vulnerable to multi-pass traps.  
- No opponent modelling.  
- Aggressive early-slot bidding can leave the agent energy-starved if repeatedly outbid.  
- Dive evaluation only considers the six pure directions.  
- Combat randomness is not simulated; decisions are deterministic given visible state (tie-breaking noise is seedable).

---

## Installation / import

The module is a single file:

```
paint_arena_external_agent_TempoAnchor.py
```

Place it on `PYTHONPATH` alongside the supplied `source` directory (or keep the relative layout produced by the ZIP).

Typical usage from the engine side:

```python
import paint_arena_external_agent_TempoAnchor as tempo

# Bidding
choice = tempo.choose_bid_for_player(game, player)   # -> (slot, bid) or None
if choice:
    game.place_bid(player.name, choice[0], choice[1])

# Planning
plan = tempo.plan_actions_for_player(game, player)   # -> List[engine.PlannedAction]
game.plan(player.name, plan)
```

Optional:

```python
tempo.set_seed(12345)          # reproducible tie-breaking
diag = tempo.get_agent_diagnostics()
last = tempo.get_last_decision()
```

### Import / run command used for testing

```bash
cd /home/workdir/artifacts
PYTHONPATH=PaintArena_AI_Consolidated/source python3 test_TempoAnchor.py
```

---

## Configuration

No external configuration files. Internal constants (energy floor, slot priority weights, card-value estimates) live at the top of the module and can be adjusted if desired. The agent accepts an optional `profile` argument for interface compatibility but ignores it; all behaviour is driven by the internal heuristic.

---

## Limitations

- Designed and tested primarily against the Keep board (2- and 4-player official setups). Bloom and other player counts are handled by the same code paths but have received less exercise.
- Does not read future RNG state or hidden information.
- Does not modify engine, simulation, board, or any existing AI modules.
- Diagnostics are written to a module-level dictionary only; they never alter game state.

---

## Deliverables checklist

| File | Description |
|------|-------------|
| `paint_arena_external_agent_TempoAnchor.py` | Standalone agent implementation |
| `README_TempoAnchor.md` | This file |
| `test_TempoAnchor.py` | Automated legality / interface / smoke tests |
| `INDEPENDENT_DESIGN.md` | Pre-implementation architecture note + independence confirmation |

---

## Assumptions / unresolved questions

1. The engine’s `round_index` is treated as 0-based before scoring; `ROUND_SCORING` keys are 1-based. The agent uses `round_index + 1` when looking up the next scoring table.
2. For player counts other than 2 or 4 the Keep official colour/start constraints may raise; the test harness falls back to synthetic starts for pure legality checks.
3. Exact grenade blast radius and placement distance are taken from `sim.GRENADE_MAX_PLACEMENT_DISTANCE` when present; a conservative default of 3 is used otherwise.
4. The agent never inspects competitive AI source files; any behavioural comparison must be performed by the external test harness.
