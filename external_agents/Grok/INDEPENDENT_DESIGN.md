# Independent Design Note — TempoAnchor

**Prepared before any implementation code was written.**  
Date: 2026-12-05

## 1. Architecture conceived from the rules only

After reading only the development brief, `paint_arena_sim_v16.py`, and `paint_arena_engine_v19.py` (and the board JSON files), the following decision architecture was designed.

### Core strategic hypothesis

Initiative (early bidding-slot number) is the scarcest and most reusable resource in Paint Arena. Because actions resolve in passes ordered by bidding slot, the player who owns slot 1 acts first in every pass. That first-mover advantage compounds across movement, shooting, and scoring-space claims. Therefore the agent should:

- treat early slots as high-value investments,
- convert that tempo into positional control of upcoming scoring colours,
- use remaining energy for selective, high-probability eliminations and late-round contests,
- keep units distributed so that the formation can both threaten and claim space.

Energy is a secondary currency that must be managed against the remaining rounds. Spending everything early leaves the agent unable to contest final scoring or respond to outbids.

### Decision layers

1. **Bidding policy (utility auction)**  
   For each available slot, compute a scalar utility:
   ```
   utility = slot_priority_weight(slot) * card_value_estimate(slot.cards)
             - energy_cost_penalty(bid, remaining_energy, rounds_left)
             + tempo_bonus_if_early
   ```
   Select the (slot, minimal legal printed bid) pair that maximises utility while leaving a soft energy reserve. Prefer the lowest printed bid that still wins the slot; escalate only when the slot is contested and the utility remains positive.

2. **Planning policy (scored candidate generation)**  
   Enumerate legal (card, unit, path/target) combinations from the player’s available cards and living units (respecting the two-actions-per-unit rule). Score each candidate with a multi-factor heuristic:

   - Scoring-space approach value (distance to next active colours, weighted by remaining rounds and point value)
   - Elimination threat value (hit probability × target value: ability units > scoring holders > ordinary units)
   - Safety / cover value (Sneaky + cover, or movement into safer positions)
   - Energy economy (STEP / REST / STAMINA synergy when energy is low)
   - Formation / distribution bonus (prefer spreading actions)

   Greedily select the highest-scoring feasible candidates until the required action count is reached. No deep tree search is used; the agent remains a pure heuristic system so that its behaviour is transparent and independent of any existing AI search patterns.

3. **Mode switching**  
   Soft modes driven by game state:
   - Early game (rounds 1–3): prioritise tempo + energy generation.
   - Mid game (rounds 4–6): prioritise scoring-space control and selective pressure.
   - Late game (rounds 7–8): spend energy more aggressively, prioritise immediate points and kills.

### Strategic identity (one sentence)

TempoAnchor is a tempo-first positional controller that buys early initiative, converts it into scoring-space pressure, and spends residual energy on high-probability eliminations while keeping a formation-wide action distribution.

### Behavioural principles (concrete)

1. Early slots (especially 1 and 2) are valued higher than raw card count when energy permits.
2. Movement destinations are ranked by proximity to the next active scoring colours and by safety.
3. Shoot / Quick-Shot / Move-and-Shoot are taken only when estimated hit chance is meaningful or the target is high-value.
4. A soft energy floor is maintained proportional to remaining rounds; the floor is relaxed in the final two rounds.
5. Actions are spread across units; a single unit rarely receives both of its allowed actions unless the second action is a clear high-value shot or scoring move.
6. Ability cards (Accuracy, Dodge, Fast, Smart, Sneaky, Stamina) are accepted when they appear in a bidding slot and the energy cost is acceptable; they are not chased at the expense of tempo.

### Distinctiveness claim (self-contained)

The architecture is built around an explicit, hand-crafted utility function that jointly optimises slot number, energy residual, and scoring-space geometry. It does not use profile dictionaries, weight vectors inherited from any other agent, or opponent-modelling rollouts. Its observable behaviour is therefore expected to differ from any agent whose primary axis is pure elimination pressure, pure ability acquisition, or pure energy conservation.

### Situations that change strategy

- Energy below the soft floor → shift toward STEP / REST / energy-generating moves and cheaper slots.
- Final two rounds → raise willingness to spend energy and accept lower-probability shots.
- Multiple units already adjacent to high-value scoring spaces → bias toward Shoot / Flag actions.
- Own units low on the board or recently respawned → prioritise re-entry movement over aggression.

### Known weaknesses / failure modes

- The 1-ply heuristic can be out-manoeuvred by an opponent that plans multi-pass traps.
- No opponent modelling means the agent does not deliberately deny an opponent’s most likely high-value move.
- Aggressive early-slot bidding can leave the agent energy-starved if repeatedly outbid on the same slot.
- Dive paths are only evaluated along the six pure directions; more complex multi-direction routes are never considered.
- Randomness in combat dice and card draws is not simulated; decisions are deterministic given the visible state (except for intentional tie-breaking noise that can be seeded).

## 2. Rule / engine files inspected

- `paint_arena_sim_v16.py` — full rules, board, units, movement, combat, energy, scoring, abilities, decks.
- `paint_arena_engine_v19.py` — phases, bidding, planning, PlannedAction, execution order, logging, simple baseline planner (used only as a reference for the public interface, not for policy).
- `keep_board_setup_v14.json`, `bloom_board_setup_v1.json` — board geometry.
- Brief itself and the public constants (BID_VALUES, ACTION_COUNTS, ROUND_SCORING, slot_capacities).

## 3. Confirmation of independence

I did **not** open, read, import, or otherwise inspect any of the following files:

- `paint_arena_competitive_v24.py`
- `paint_arena_competitive_v25.py`
- `paint_arena_competitive_v26.py`
- `paint_arena_competitive_v27.py`
- `paint_arena_competitive_v28.py`
- `paint_arena_competitive_v29.py`

I also did not ask any other model to summarise those implementations. The agent’s decision logic was written from the design above and from the public engine / simulation interfaces only.

## 4. Third-party code / libraries

Standard library only: `collections`, `random`, `math`, `typing`, `dataclasses`, `json`, `os`. No external packages.
