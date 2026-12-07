"""
Paint Arena external agent: TempoAnchor

Independent decision-making AI designed from first principles using only the
public engine/simulation interfaces. See INDEPENDENT_DESIGN.md for the
pre-implementation architecture note.
"""
from __future__ import annotations

from collections import Counter
from typing import Dict, List, Optional, Tuple, Any, Set
import math
import random
import os
import sys

# ---------------------------------------------------------------------------
# Import the engine and simulation modules.  The source directory must be on
# PYTHONPATH (or the caller must have already imported them).
# ---------------------------------------------------------------------------
try:
    import paint_arena_engine_v19 as engine
    import paint_arena_sim_v16 as sim
except ImportError:
    # Allow running from the artifacts directory when the source tree is a sibling.
    _here = os.path.dirname(os.path.abspath(__file__))
    _candidates = [
        os.path.join(_here, "PaintArena_AI_Consolidated", "source"),
        os.path.join(_here, "source"),
        os.path.join(os.path.dirname(_here), "PaintArena_AI_Consolidated", "source"),
        "/home/workdir/artifacts/PaintArena_AI_Consolidated/source",
    ]
    for p in _candidates:
        if os.path.isdir(p) and p not in sys.path:
            sys.path.insert(0, p)
    import paint_arena_engine_v19 as engine
    import paint_arena_sim_v16 as sim

# ---------------------------------------------------------------------------
# Constants used only by this agent (not taken from any competitive AI)
# ---------------------------------------------------------------------------
LEGAL_BIDS = list(engine.BID_VALUES)  # [0,1,2,3,5,7,9,12,15,19,23,27,32]

# Card categories for evaluation
MOVE_CARDS = {"WALK", "RUN", "DIVE", "STEP", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE"}
SHOOT_CARDS = {"SHOOT", "QUICK_SHOT", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE"}
ENERGY_CARDS = {"STEP", "REST", "THINK"}
ABILITY_CARDS = {
    "ABILITY_ACCURACY", "ABILITY_DODGE", "ABILITY_FAST",
    "ABILITY_SMART", "ABILITY_SNEAKY", "ABILITY_STAMINA",
}
SPECIAL_CARDS = {"FLAG", "GRENADE", "DIVE", "QUICK_SHOT", "THINK"}

# Soft energy floor per remaining round (heuristic)
ENERGY_PER_ROUND_FLOOR = 2.5

# Module-level diagnostics (does not affect decisions)
LAST_DECISION: Dict[str, Any] = {}
_RNG = random.Random()  # can be reseeded externally


def set_seed(seed: Optional[int]) -> None:
    """Optional reproducibility hook."""
    global _RNG
    _RNG = random.Random(seed)


# ---------------------------------------------------------------------------
# Public diagnostics
# ---------------------------------------------------------------------------
def get_agent_diagnostics() -> Dict[str, Any]:
    return {
        "name": "TempoAnchor",
        "version": "1.0.0",
        "strategic_identity": (
            "Tempo-first positional controller that buys early initiative, "
            "converts it into scoring-space pressure, and spends residual "
            "energy on high-probability eliminations while keeping a "
            "formation-wide action distribution."
        ),
        "principles": [
            "Value early bidding slots highly for pass-order tempo.",
            "Rank movement by proximity to upcoming scoring colours.",
            "Shoot only when hit chance or target value is meaningful.",
            "Maintain a soft energy floor proportional to remaining rounds.",
            "Spread actions across units; avoid over-committing one unit.",
            "Accept ability cards when energy cost is acceptable; do not chase them.",
        ],
        "architecture": "Heuristic utility auction for bidding + multi-factor scored candidate generation for planning. No deep search, no opponent modelling, no inherited profiles.",
        "last_decision": dict(LAST_DECISION),
    }


def get_last_decision() -> Dict[str, Any]:
    return dict(LAST_DECISION)


# ---------------------------------------------------------------------------
# Helpers – pure functions over visible game state
# ---------------------------------------------------------------------------
def _living_units(player: sim.Player) -> List[sim.Unit]:
    return [u for u in player.units if u.alive and u.position is not None]


def _respawn_ready(player: sim.Player) -> List[sim.Unit]:
    return list(getattr(player, "respawn_ready", []) or [])


def _occupied(game: engine.PaintArenaGame) -> Set[sim.Hex]:
    return game.occupied()


def _next_scoring(game: engine.PaintArenaGame) -> Dict[str, int]:
    """Scoring colours that will be active at the end of the current round."""
    # round_index is 0-based before scoring; ROUND_SCORING is 1-based.
    rnd = min(game.round_index + 1, 8)
    return dict(engine.ROUND_SCORING.get(rnd, {}))


def _rounds_left(game: engine.PaintArenaGame) -> int:
    return max(0, 8 - game.round_index)


def _energy_floor(game: engine.PaintArenaGame) -> float:
    return ENERGY_PER_ROUND_FLOOR * _rounds_left(game)


def _slot_priority(slot_number: int, player_count: int) -> float:
    """Higher is better. Slot 1 is most valuable."""
    # Linear decay with a bonus for the absolute first slot.
    max_slot = player_count
    base = (max_slot + 1 - slot_number) / max_slot
    if slot_number == 1:
        base += 0.35
    elif slot_number == 2:
        base += 0.12
    return base


def _estimate_card_value(card: str, game: engine.PaintArenaGame) -> float:
    """Rough intrinsic value of a single card in the current context."""
    c = card.upper()
    scoring = _next_scoring(game)
    rounds = _rounds_left(game)
    v = 0.4  # baseline
    if c in MOVE_CARDS:
        v += 0.6
        if c == "DIVE":
            v += 0.25
        if c in ("MOVE_AND_SHOOT", "SHOOT_AND_MOVE"):
            v += 0.35
    if c in SHOOT_CARDS:
        v += 0.55
        if c == "QUICK_SHOT":
            v += 0.15
    if c in ENERGY_CARDS:
        v += 0.75
    if c in ABILITY_CARDS:
        # Abilities are long-term investments; less valuable late.
        v += 0.7 * (rounds / 8.0)
    if c == "FLAG":
        v += 0.5 if scoring else 0.2
    if c == "GRENADE":
        v += 0.45
    if c == "THINK":
        v += 0.25
    if c == "REST":
        v += 0.35
    return v


def _estimate_slot_cards_value(cards: List[str], game: engine.PaintArenaGame) -> float:
    return sum(_estimate_card_value(c, game) for c in cards)


def _minimal_winning_bid(slot: engine.BidSlot, energy: int) -> Optional[int]:
    """Lowest legal printed bid that can claim (or keep) the slot."""
    current = slot.bid_value
    for b in LEGAL_BIDS:
        if b > energy:
            break
        if current is None or b > current:
            return b
    return None


def _shot_quality(game: engine.PaintArenaGame, shooter: sim.Unit,
                  target_player: sim.Player, target: sim.Unit,
                  dice_rate: int = 1) -> float:
    """Approximate hit probability (0–1)."""
    if shooter.position is None or target.position is None:
        return 0.0
    line = game.board.shooting_line(shooter.position, target.position)
    if line is None:
        return 0.0
    occupied = _occupied(game)
    if game.board.shot_blocked_by_wall_or_unit(line, occupied):
        return 0.0
    cover = game.board.behind_cover(line)
    if target.ability == "SNEAKY" and cover:
        return 0.0
    between = max(0, len(line) - 2)
    dice = sim.adjusted_shoot_dice(
        between * dice_rate,
        accuracy=shooter.ability == "ACCURACY",
        dodge=target.ability == "DODGE" and not cover,
    )
    miss = 0.5 if cover else (1.0 / 6.0)
    if dice <= 0:
        return 1.0
    success_per_die = 0.5 if cover else (5.0 / 6.0)
    return success_per_die ** dice


def _reachable(game: engine.PaintArenaGame, unit: sim.Unit,
               max_steps: int, occupied: Set[sim.Hex]) -> List[Tuple[sim.Hex, List[sim.Hex]]]:
    """BFS reachable positions with paths of length <= max_steps."""
    if unit.position is None or max_steps <= 0:
        return [(unit.position, [])] if unit.position else []
    start = unit.position
    options: List[Tuple[sim.Hex, List[sim.Hex]]] = [(start, [])]
    frontier = [(start, [])]
    seen = {start}
    while frontier:
        pos, path = frontier.pop(0)
        if len(path) >= max_steps:
            continue
        for nxt in sim.neighbors(pos):
            if nxt in seen:
                continue
            if not game.board.can_step(pos, nxt, occupied):
                continue
            seen.add(nxt)
            new_path = path + [nxt]
            options.append((nxt, new_path))
            frontier.append((nxt, new_path))
    return options


def _dive_options(game: engine.PaintArenaGame, unit: sim.Unit,
                  occupied: Set[sim.Hex]) -> List[Tuple[sim.Hex, List[sim.Hex]]]:
    """Straight-line dive paths (max 3 steps)."""
    if unit.position is None:
        return []
    options = []
    for direction in sim.HEX_DIRECTIONS:
        path: List[sim.Hex] = []
        cur = unit.position
        for _ in range(3):
            nxt = sim.hex_add(cur, direction)
            if not game.board.can_step(cur, nxt, occupied):
                break
            path.append(nxt)
            cur = nxt
        if path:
            options.append((cur, path))
    return options


def _scoring_value(pos: Optional[sim.Hex], scoring: Dict[str, int],
                   board: sim.HexBoard) -> float:
    if pos is None:
        return 0.0
    colour = board.scoring_colors.get(pos)
    if colour and colour in scoring:
        return float(scoring[colour])
    return 0.0


def _distance_to_nearest_scoring(pos: Optional[sim.Hex], scoring: Dict[str, int],
                                 board: sim.HexBoard) -> float:
    if pos is None:
        return 99.0
    targets = [c for c, col in board.scoring_colors.items() if col in scoring]
    if not targets:
        return 99.0
    return min(sim.hex_distance(pos, t) for t in targets)


def _move_steps(card: str, unit: sim.Unit) -> int:
    c = card.upper()
    if c == "WALK":
        return 2 if unit.ability == "FAST" else 1
    return {
        "RUN": 2, "DIVE": 3, "STEP": 1,
        "MOVE_AND_SHOOT": 1, "SHOOT_AND_MOVE": 1,
    }.get(c, 0)


# ---------------------------------------------------------------------------
# Bidding
# ---------------------------------------------------------------------------
def choose_bid_for_player(game: engine.PaintArenaGame, player: sim.Player,
                          profile=None, current_player_slot=None
                          ) -> Optional[Tuple[int, int]]:
    """
    Return (slot_number, bid_value) or None if no legal bid exists.
    """
    global LAST_DECISION
    energy = player.energy
    if energy < 0:
        energy = 0
    n = len(game.players)
    rounds = _rounds_left(game)
    floor = _energy_floor(game)

    # Already holding a slot? (engine only calls again when outbid)
    for s in game.bid_slots.values():
        if s.bidder == player.name:
            # Should not happen under normal engine flow, but be safe.
            return None

    candidates: List[Tuple[float, int, int]] = []  # (utility, slot, bid)

    for slot in game.bid_slots.values():
        min_bid = _minimal_winning_bid(slot, energy)
        if min_bid is None:
            continue
        # Evaluate a few bid levels (minimal and a couple of escalations)
        bid_options = [b for b in LEGAL_BIDS if b >= min_bid and b <= energy]
        # Prefer the cheapest few; no need to evaluate every high bid
        bid_options = bid_options[:4] if len(bid_options) > 4 else bid_options

        card_val = _estimate_slot_cards_value(slot.cards, game)
        priority = _slot_priority(slot.number, n)

        for bid in bid_options:
            residual = energy - bid
            # Penalty if residual falls below soft floor
            energy_pen = 0.0
            if residual < floor:
                energy_pen = (floor - residual) * 0.35
            # Late-game willingness to spend
            late_bonus = 0.15 * max(0, 3 - rounds) * (priority + card_val * 0.2)

            util = (
                priority * 2.4
                + card_val * 0.55
                - bid * 0.09
                - energy_pen
                + late_bonus
            )
            # Small preference for lower absolute bids when utilities are close
            util -= bid * 0.01
            candidates.append((util, slot.number, bid))

    if not candidates:
        LAST_DECISION = {
            "phase": "bidding",
            "player": player.name,
            "choice": None,
            "reason": "no legal bid available",
            "energy": energy,
        }
        return None

    candidates.sort(key=lambda x: (-x[0], x[2], x[1]))  # best util, then cheaper, then lower slot
    best_util, best_slot, best_bid = candidates[0]

    LAST_DECISION = {
        "phase": "bidding",
        "player": player.name,
        "slot": best_slot,
        "bid": best_bid,
        "utility": round(best_util, 3),
        "energy_before": energy,
        "energy_after": energy - best_bid,
        "rounds_left": rounds,
        "energy_floor": round(floor, 1),
        "top_candidates": [
            {"util": round(u, 3), "slot": s, "bid": b}
            for u, s, b in candidates[:5]
        ],
    }
    return (best_slot, best_bid)


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------
def _score_candidate(game: engine.PaintArenaGame, player: sim.Player,
                     card: str, unit: sim.Unit,
                     path: List[sim.Hex],
                     target_player: Optional[str],
                     target_unit: Optional[int],
                     grenade_token: Optional[sim.Hex],
                     scoring: Dict[str, int],
                     rounds: int,
                     energy: int) -> float:
    """Multi-factor score for a single planned action."""
    c = card.upper()
    score = 0.0
    dest = path[-1] if path else unit.position

    # --- Movement / scoring-space ---
    if c in MOVE_CARDS and dest is not None:
        sv = _scoring_value(dest, scoring, game.board)
        dist = _distance_to_nearest_scoring(dest, scoring, game.board)
        score += sv * 1.8
        score += max(0.0, 6.0 - dist) * 0.35
        # Prefer actually moving
        score += len(path) * 0.15
        if unit.ability == "STAMINA":
            score += 0.4  # free energy on any move
        if c == "STEP":
            score += 0.55  # explicit energy gain
        if c == "DIVE":
            score += 0.2 * len(path)

    # --- Shooting ---
    if c in SHOOT_CARDS and target_player and target_unit is not None:
        tp = game.by_name.get(target_player)
        if tp:
            tu = next((u for u in tp.living_units() if u.number == target_unit), None)
            if tu:
                dice_rate = 2 if c == "QUICK_SHOT" else 1
                q = _shot_quality(game, unit, tp, tu, dice_rate=dice_rate)
                target_val = 1.0
                if tu.ability:
                    target_val += 0.7
                # Bonus if target sits on a scoring space
                if _scoring_value(tu.position, scoring, game.board) > 0:
                    target_val += 0.5
                score += q * target_val * 2.2
                # Prefer shorter range slightly
                if unit.position and tu.position:
                    score += max(0, 4 - sim.hex_distance(unit.position, tu.position)) * 0.08

    # --- Energy generation ---
    if c == "REST":
        score += 0.9 if energy < _energy_floor(game) + 4 else 0.35
    if c == "THINK":
        score += 0.3
    if c in ABILITY_CARDS:
        score += 0.65 * (rounds / 8.0)

    # --- Special ---
    if c == "FLAG":
        score += 0.7 if scoring else 0.25
    if c == "GRENADE" and grenade_token is not None:
        score += 0.55

    # Soft preference for using living units that are already on the board
    if unit.position is None:
        score -= 1.5  # respawn handling is separate; prefer active units

    return score


def _best_shoot_target(game: engine.PaintArenaGame, player: sim.Player,
                       unit: sim.Unit, card: str
                       ) -> Tuple[Optional[str], Optional[int], float]:
    """Return (target_player, target_unit_number, quality)."""
    best = (None, None, 0.0)
    dice_rate = 2 if card.upper() == "QUICK_SHOT" else 1
    for enemy in game.players:
        if enemy.name == player.name:
            continue
        for tu in enemy.living_units():
            q = _shot_quality(game, unit, enemy, tu, dice_rate=dice_rate)
            if q <= 0:
                continue
            val = q
            if tu.ability:
                val += 0.25
            if val > best[2]:
                best = (enemy.name, tu.number, val)
    return best


def _best_move_path(game: engine.PaintArenaGame, unit: sim.Unit,
                    card: str, occupied: Set[sim.Hex],
                    scoring: Dict[str, int]
                    ) -> List[sim.Hex]:
    steps = _move_steps(card, unit)
    if steps <= 0 or unit.position is None:
        return []
    if card.upper() == "DIVE":
        options = _dive_options(game, unit, occupied)
    else:
        options = _reachable(game, unit, steps, occupied)

    if not options:
        return []

    # Prefer: land on scoring space > closer to scoring > longer path
    def key(item):
        dest, path = item
        sv = _scoring_value(dest, scoring, game.board)
        dist = _distance_to_nearest_scoring(dest, scoring, game.board)
        return (sv, -dist, len(path))

    options.sort(key=key, reverse=True)
    return options[0][1][:steps]


def _grenade_placement(game: engine.PaintArenaGame, unit: sim.Unit
                       ) -> Optional[sim.Hex]:
    """Simple heuristic: place near the densest cluster of enemy units within range."""
    if unit.position is None:
        return None
    # GRENADE_MAX_PLACEMENT_DISTANCE is defined in sim
    max_d = getattr(sim, "GRENADE_MAX_PLACEMENT_DISTANCE", 3)
    best_pos = None
    best_score = -1
    occupied = _occupied(game)
    # Sample nearby empty cells
    for cell in game.board.cells:
        if cell in occupied or cell in game.board.barrels:
            continue
        d = sim.hex_distance(unit.position, cell)
        if d > max_d or d < 1:
            continue
        # Count enemies within grenade effect distance (roughly 1–2)
        hit = 0
        for enemy in game.players:
            if enemy.name == unit.owner:
                continue
            for eu in enemy.living_units():
                if eu.position and sim.hex_distance(cell, eu.position) <= 1:
                    hit += 1
        if hit > best_score:
            best_score = hit
            best_pos = cell
    return best_pos if best_score > 0 else None


def plan_actions_for_player(game: engine.PaintArenaGame, player: sim.Player,
                            profile=None) -> List[engine.PlannedAction]:
    """
    Return exactly game.action_count PlannedAction objects.
    """
    global LAST_DECISION
    capacity = game.action_count
    scoring = _next_scoring(game)
    rounds = _rounds_left(game)
    energy = player.energy
    occupied = _occupied(game)

    # Available cards = player deck + bid cards
    available = Counter(sim.PLAYER_ACTION_DECK)
    bid_cards = list(game.bid_cards.get(player.name, []))
    available.update(bid_cards)

    living = _living_units(player)
    # Also consider units that are alive but off-board (respawn) – they can
    # still receive actions; the engine will consume a respawn if ready.
    all_units = [u for u in player.units if u.alive]
    if not all_units:
        all_units = list(player.units)  # fallback

    unit_action_count: Counter = Counter()
    chosen: List[engine.PlannedAction] = []
    used_cards: Counter = Counter()
    decision_log: List[Dict[str, Any]] = []

    # Build a pool of candidate actions
    candidates: List[Tuple[float, engine.PlannedAction, str]] = []

    for unit in all_units:
        for card, cnt in list(available.items()):
            if cnt <= 0:
                continue
            c = card.upper()
            path: List[sim.Hex] = []
            t_player: Optional[str] = None
            t_unit: Optional[int] = None
            grenade: Optional[sim.Hex] = None
            targets: List[Tuple[str, int]] = []

            if c in MOVE_CARDS and unit.position is not None:
                # Temporarily free the unit's own hex for pathfinding
                occ = set(occupied)
                occ.discard(unit.position)
                path = _best_move_path(game, unit, c, occ, scoring)

            if c in SHOOT_CARDS and unit.position is not None:
                tp, tu, q = _best_shoot_target(game, player, unit, c)
                if tp is not None:
                    t_player, t_unit = tp, tu

            if c == "GRENADE" and unit.position is not None:
                grenade = _grenade_placement(game, unit)

            # For pure ability / rest / think / flag cards we still generate
            # a candidate; the score function will rank them.
            sc = _score_candidate(
                game, player, c, unit, path,
                t_player, t_unit, grenade,
                scoring, rounds, energy,
            )
            # Small random jitter for tie-breaking (seeded)
            sc += _RNG.random() * 0.02

            pa = engine.PlannedAction(
                card=c,
                unit_number=unit.number,
                target_player=t_player,
                target_unit_number=t_unit,
                path=list(path),
                grenade_token=grenade,
                targets=targets,
            )
            candidates.append((sc, pa, c))

    # Greedy selection respecting card availability and unit limits
    candidates.sort(key=lambda x: -x[0])
    card_left = Counter(available)

    for sc, pa, c in candidates:
        if len(chosen) >= capacity:
            break
        if card_left[c] <= 0:
            continue
        if unit_action_count[pa.unit_number] >= 2:
            continue
        # Accept
        chosen.append(pa)
        card_left[c] -= 1
        unit_action_count[pa.unit_number] += 1
        used_cards[c] += 1
        decision_log.append({
            "card": c,
            "unit": pa.unit_number,
            "score": round(sc, 3),
            "path_len": len(pa.path),
            "target": f"{pa.target_player}:{pa.target_unit_number}" if pa.target_player else None,
        })

    # Pad with residual legal cards if we somehow fell short
    # (should be rare; engine requires exact count)
    while len(chosen) < capacity:
        # Prefer any remaining card on a unit that still has capacity
        padded = False
        for unit in all_units:
            if unit_action_count[unit.number] >= 2:
                continue
            for card, cnt in card_left.items():
                if cnt <= 0:
                    continue
                pa = engine.PlannedAction(card=card.upper(), unit_number=unit.number)
                chosen.append(pa)
                card_left[card] -= 1
                unit_action_count[unit.number] += 1
                used_cards[card] += 1
                decision_log.append({
                    "card": card.upper(),
                    "unit": unit.number,
                    "score": 0.0,
                    "path_len": 0,
                    "target": None,
                    "padded": True,
                })
                padded = True
                break
            if padded:
                break
        if not padded:
            # Absolute fallback – should never reach here in a legal game state
            u = all_units[0] if all_units else player.units[0]
            pa = engine.PlannedAction(card="REST", unit_number=u.number)
            chosen.append(pa)
            decision_log.append({"card": "REST", "unit": u.number, "score": 0.0, "fallback": True})

    # Trim just in case
    chosen = chosen[:capacity]

    LAST_DECISION = {
        "phase": "planning",
        "player": player.name,
        "round": game.round_index + 1,
        "action_count": capacity,
        "scoring_colours": scoring,
        "energy": energy,
        "bid_cards": bid_cards,
        "chosen": decision_log,
        "unit_loads": dict(unit_action_count),
    }
    return chosen


# ---------------------------------------------------------------------------
# Self-test helpers (imported by test_TempoAnchor.py)
# ---------------------------------------------------------------------------
def _self_check_imports():
    assert hasattr(engine, "PlannedAction")
    assert hasattr(engine, "PaintArenaGame")
    assert callable(choose_bid_for_player)
    assert callable(plan_actions_for_player)
    return True
