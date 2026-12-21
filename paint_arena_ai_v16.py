
"""
Paint Arena AI policy prototype v1.6.

Adds three distinct AI decision styles on top of the corrected v1.5 rules/board:
- Aggressive: values legal shots, grenades, kills, and enemy proximity.
- Strategic: values active scoring spaces, safe positioning, and energy.
- Balanced: combines scoring, combat, and resource management.

This is a decision-policy layer, not yet a complete autonomous match engine.
It uses the corrected v1.5 mechanics module and 13 legal bid values across
player-count-specific bidding slots.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Iterable
from pathlib import Path
import importlib.util
import random

HERE = __file__
SIM_PATH = HERE.replace("paint_arena_ai_v16.py", "paint_arena_sim_v16.py")
spec = importlib.util.spec_from_file_location("paint_arena_sim_v16", SIM_PATH)
sim = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(sim)

Hex = sim.Hex
HexBoard = sim.HexBoard
Player = sim.Player
Unit = sim.Unit
hex_distance = sim.hex_distance
edge_key = sim.edge_key

@dataclass(frozen=True)
class AIProfile:
    name: str
    scoring_weight: float
    combat_weight: float
    energy_weight: float
    safety_weight: float
    aggression: float

# Easy profiles are deliberately heuristic, but avoid extreme weights that
# make a personality ignore scoring or combat entirely.
AGGRESSIVE = AIProfile("Aggressive", 0.95, 1.65, 0.40, 0.45, 0.95)
STRATEGIC  = AIProfile("Strategic", 1.65, 0.85, 0.90, 1.05, 0.40)
BALANCED   = AIProfile("Balanced", 1.35, 1.15, 0.75, 0.80, 0.65)
SPECIALIST = AIProfile("Specialist", 1.10, 1.00, 1.35, 1.15, 0.50)
DEFENSIVE = AIProfile("Defensive", 1.35, 0.65, 1.00, 1.65, 0.25)
OPPORTUNISTIC = AIProfile("Opportunistic", 1.45, 1.25, 0.70, 0.75, 0.78)
ENERGY_EFFICIENT = AIProfile("Energy Efficient", 1.25, 0.65, 1.80, 1.10, 0.30)
PROFILES = {p.name.lower(): p for p in (
    AGGRESSIVE, STRATEGIC, BALANCED, SPECIALIST, DEFENSIVE,
    OPPORTUNISTIC, ENERGY_EFFICIENT
)}

@dataclass
class Decision:
    card: str
    unit_number: Optional[int]
    target: Optional[Hex]
    score: float
    reason: str

def living_enemies(player: Player, players: Iterable[Player]):
    return [(owner, unit) for owner in players if owner.name != player.name
            for unit in owner.living_units()]

def occupied_cells(players: Iterable[Player]) -> set[Hex]:
    return {u.position for p in players for u in p.living_units()
            if u.position is not None}

def legal_shot(board: HexBoard, shooter: Unit, target: Unit,
               occupied: set[Hex]) -> bool:
    if not shooter.alive or not target.alive or shooter.position is None or target.position is None:
        return False
    if shooter.owner == target.owner:
        return False
    line = board.shooting_line(shooter.position, target.position)
    if line is None or board.shot_blocked_by_wall_or_unit(line, occupied):
        return False
    if target.ability == "SNEAKY" and board.behind_cover(line):
        return False
    return True

def best_shot(board: HexBoard, player: Player, players: list[Player],
              shooter: Unit, occupied: set[Hex], dice_per_open_space: int = 1):
    candidates = []
    for owner, target in living_enemies(player, players):
        if legal_shot(board, shooter, target, occupied):
            line = board.shooting_line(shooter.position, target.position)
            between = max(0, len(line)-2)
            dice = sim.adjusted_shoot_dice(
                between * dice_per_open_space,
                accuracy=shooter.ability == "ACCURACY",
                dodge=target.ability == "DODGE" and not board.behind_cover(line)
            )
            # A die misses on NO (1/6); BLOCKED also misses behind cover (2/6).
            cover = board.behind_cover(line)
            miss_per_die = 0.5 if cover else (1.0 / 6.0)
            success_per_die = 0.5 if cover else (5.0 / 6.0)
            hit_chance = 1.0 if dice == 0 else success_per_die ** dice
            # A target with no nearby allies is marginally less urgent to remove.
            candidates.append((hit_chance, owner, target, dice))
    return max(candidates, key=lambda x: x[0], default=None)

def _bfs_paths(board: HexBoard, start: Hex, occupied: set[Hex], max_steps: int,
               neighbor_key=None):
    frontier = [(start, [])]
    seen = {start}
    found = [(start, [])]
    for pos, path in frontier:
        if len(path) >= max_steps:
            continue
        neighbors = sim.neighbors(pos)
        if neighbor_key is not None:
            neighbors = sorted(neighbors, key=neighbor_key)
        for nxt in neighbors:
            if nxt in seen or not board.can_step(pos, nxt, occupied - {start}):
                continue
            seen.add(nxt)
            new_path = path + [nxt]
            found.append((nxt, new_path))
            frontier.append((nxt, new_path))
    return found

def _position_value(profile: AIProfile, board: HexBoard, player: Player,
                    players: list[Player], pos: Hex, active_colors: set[str],
                    energy: int) -> float:
    """Evaluate current scoring, upcoming scoring, defensive cover, and exposure."""
    value=0.0
    current_round_colors=active_colors
    # Current-round scoring is worth its actual per-unit VP value.
    round_no=getattr(player, "_ai_round", 1)
    scoring_values={2:{"green":2,"blue":2,"red":3},3:{"blue":3},4:{"green":3},5:{"red":3},6:{"blue":4,"red":5},7:{"green":4,"blue":5},8:{"green":4,"red":5}}
    color=board.scoring_colors.get(pos)
    if color in current_round_colors:
        value += profile.scoring_weight*1.12*(3.0+scoring_values.get(round_no,{}).get(color,0)*0.75)
    # Prepare for the next scoring window; especially important for red spaces.
    for future_round in range(round_no+1,min(9,round_no+3)):
        future=scoring_values.get(future_round,{})
        if color in future:
            value += profile.scoring_weight*1.10*future[color]*0.42/(future_round-round_no)
    scoring=[c for c,col in board.scoring_colors.items() if col in current_round_colors]
    if scoring:
        nearest=min(hex_distance(pos,c) for c in scoring)
        value += profile.scoring_weight*1.08*(2.4-min(nearest,4))*0.55
    # A small, inexpensive setup bonus for cells that score in the next
    # two rounds. This helps avoid spending the whole game chasing only the
    # currently active color.
    future_targets=[]
    for future_round in range(round_no+1,min(9,round_no+3)):
        future_colors=set(scoring_values.get(future_round,{}))
        if future_colors:
            future_targets.extend((cell,1.0/(future_round-round_no))
                                  for cell,col in board.scoring_colors.items()
                                  if col in future_colors)
    if future_targets:
        approach=max((weight*(2.2-min(hex_distance(pos,cell),4))
                      for cell,weight in future_targets),default=0.0)
        value += profile.scoring_weight*1.08*0.16*approach
    enemies=[u for _,u in living_enemies(player,players) if u.position is not None]
    if enemies:
        distances=[hex_distance(pos,u.position) for u in enemies]
        nearest=min(distances)
        value += profile.combat_weight*max(0.0,3.5-nearest)*0.22
        value += profile.safety_weight*min(nearest,5)*0.18
        # Penalize exposed positions that multiple opponents can shoot directly.
        exposed=0
        for owner in players:
            if owner.name==player.name: continue
            for enemy in owner.living_units():
                if enemy.position is None: continue
                line=board.shooting_line(enemy.position,pos)
                if line and not board.shot_blocked_by_wall_or_unit(line,occupied_cells(players)-{pos}):
                    if not board.behind_cover(line): exposed+=1
        value -= profile.safety_weight*0.42*exposed
        # A barrel immediately before this destination on an enemy firing line grants cover.
        cover_sources=0
        for owner in players:
            if owner.name==player.name: continue
            for enemy in owner.living_units():
                if enemy.position is None: continue
                line=board.shooting_line(enemy.position,pos)
                if line and len(line)>=2 and line[-2] in board.barrels:
                    cover_sources+=1
        value += profile.safety_weight*0.85*cover_sources
    value += profile.energy_weight*min(energy,10)*0.025
    return value


def _make_position_evaluator(profile: AIProfile, board: HexBoard, player: Player,
                            players: list[Player], active_colors: set[str],
                            energy: int):
    """Build an exact evaluator with per-decision invariants precomputed.

    Enemy units, occupied cells, and active scoring cells do not change while
    one movement choice is being scored. Hoisting those scans out of the
    candidate loop avoids repeating identical work without changing values.
    """
    round_no = getattr(player, "_ai_round", 1)
    scoring_values = {
        2: {"green": 2, "blue": 2, "red": 3},
        3: {"blue": 3},
        4: {"green": 3},
        5: {"red": 3},
        6: {"blue": 4, "red": 5},
        7: {"green": 4, "blue": 5},
        8: {"green": 4, "red": 5},
    }
    scoring = [c for c, color in board.scoring_colors.items()
               if color in active_colors]
    future_targets = [
        (cell, 1.0 / (future_round - round_no))
        for future_round in range(round_no + 1, min(9, round_no + 3))
        for cell, color in board.scoring_colors.items()
        if color in scoring_values.get(future_round, {})
    ]
    enemies = [u for _, u in living_enemies(player, players)
               if u.position is not None]
    occupied_all = occupied_cells(players) if enemies else set()

    def evaluate(pos: Hex) -> float:
        value = 0.0
        color = board.scoring_colors.get(pos)
        if color in active_colors:
            value += profile.scoring_weight * 1.12 * (
                3.0 + scoring_values.get(round_no, {}).get(color, 0) * 0.75)
        for future_round in range(round_no + 1, min(9, round_no + 3)):
            future = scoring_values.get(future_round, {})
            if color in future:
                value += (profile.scoring_weight * 1.10 * future[color] * 0.42
                          / (future_round - round_no))
        if scoring:
            nearest = min(hex_distance(pos, cell) for cell in scoring)
            value += profile.scoring_weight * 1.08 * (2.4 - min(nearest, 4)) * 0.55
        if future_targets:
            approach = max(
                (weight * (2.2 - min(hex_distance(pos, cell), 4))
                 for cell, weight in future_targets), default=0.0)
            value += profile.scoring_weight * 1.08 * 0.16 * approach
        if enemies:
            distances = [hex_distance(pos, enemy.position) for enemy in enemies]
            nearest = min(distances)
            value += profile.combat_weight * max(0.0, 3.5 - nearest) * 0.22
            value += profile.safety_weight * min(nearest, 5) * 0.18
            occupied_without_pos = occupied_all.copy()
            occupied_without_pos.discard(pos)
            exposed = 0
            for enemy in enemies:
                line = board.shooting_line(enemy.position, pos)
                if line and not board.shot_blocked_by_wall_or_unit(
                        line, occupied_without_pos):
                    if not board.behind_cover(line):
                        exposed += 1
            value -= profile.safety_weight * 0.42 * exposed
            cover_sources = 0
            for enemy in enemies:
                line = board.shooting_line(enemy.position, pos)
                if line and len(line) >= 2 and line[-2] in board.barrels:
                    cover_sources += 1
            value += profile.safety_weight * 0.85 * cover_sources
        value += profile.energy_weight * min(energy, 10) * 0.025
        return value

    return evaluate


def _player_frame_key(board: HexBoard, player: Player, pos: Hex):
    """Rotation-equivariant positional key, reusing the player's fixed frame.

    The home-space centroid and orthonormal frame are invariant for a board
    layout and player color. Cache only those exact basis values; the returned
    positional projection uses the same arithmetic and ordering as before.
    The starting-space set is part of the key so edited/custom layouts cannot
    reuse a stale frame.
    """
    starts = board.starting_spaces.get(player.color, set())
    cache_key = (player.color, frozenset(starts))
    cache = getattr(board, "_pa_player_frame_basis_cache", None)
    if cache is None:
        cache = {}
        board._pa_player_frame_basis_cache = cache
    basis = cache.get(cache_key)
    if basis is None:
        if starts:
            hq=sum(x for x,_ in starts)/len(starts); hr=sum(y for _,y in starts)/len(starts)
        else:
            hq,hr=0.0,0.0
        fq,fr=-hq,-hr
        norm=(fq*fq+fr*fr)**0.5
        if norm < 1e-9:
            fq,fr,norm=1.0,0.0,1.0
        fq,fr=fq/norm,fr/norm
        lq,lr=-fr,fq
        basis=(hq,hr,fq,fr,lq,lr)
        cache[cache_key] = basis
    hq,hr,fq,fr,lq,lr = basis
    q,r=pos
    return ((q-hq)*fq+(r-hr)*fr, (q-hq)*lq+(r-hr)*lr)

def _player_frame_path_key(board: HexBoard, player: Player, path: list[Hex], fallback: Hex):
    """Rotation-equivariant tie-break for complete paths, not just endpoints.

    Two shortest paths can reach the same endpoint. Comparing only the endpoint
    leaves their order dependent on the global HEX_DIRECTIONS enumeration.
    Compare every waypoint in the player's home-relative frame instead.
    """
    return tuple(_player_frame_key(board, player, pos) for pos in (path or [fallback]))


def choose_move(board: HexBoard, player: Player, players: list[Player],
                unit: Unit, occupied: set[Hex], max_steps: int,
                active_colors: set[str], profile: AIProfile) -> list[Hex]:
    if unit.position is None:
        return []
    # Order equal-length route discovery in the acting player's own frame.
    # BFS records only the first shortest path to each endpoint, so sorting
    # neighbors here is necessary; a later endpoint tie-break cannot recover
    # alternative paths that the visited set has already discarded.
    options = _bfs_paths(board, unit.position, occupied, max_steps,
                         neighbor_key=lambda pos: _player_frame_key(board, player, pos))
    max_steps_reachable = max(len(path) for _, path in options)
    options = [(pos, path) for pos, path in options if len(path) == max_steps_reachable]
    evaluate_position = _make_position_evaluator(
        profile, board, player, players, active_colors, player.energy)
    scored = [(evaluate_position(pos), path) for pos, path in options]
    best=max(x[0] for x in scored)
    tied=[path for score,path in scored if abs(score-best)<1e-10]
    return max(tied, key=lambda path: _player_frame_path_key(board, player, path, unit.position))

def choose_dive_path(board: HexBoard, player: Player, players: list[Player],
                     unit: Unit, occupied: set[Hex], active_colors: set[str],
                     profile: AIProfile) -> list[Hex]:
    """Choose up to three spaces in one of the six straight hex directions."""
    if unit.position is None:
        return []
    start = unit.position
    candidates = []
    evaluate_position = _make_position_evaluator(
        profile, board, player, players, active_colors, player.energy)
    for direction in sim.HEX_DIRECTIONS:
        path = []
        current = start
        for _ in range(3):
            nxt = sim.hex_add(current, direction)
            if not board.can_step(current, nxt, occupied - {start}):
                break
            path.append(nxt)
            current = nxt
        if path:
            value = evaluate_position(current)
            candidates.append((value, len(path), path))
    if not candidates:
        return []
    longest = max(len(path) for _, _, path in candidates)
    candidates = [item for item in candidates if len(item[2]) == longest]
    best=max((x[0],x[1]) for x in candidates)
    tied=[path for score,n,path in candidates if abs(score-best[0])<1e-10 and n==best[1]]
    return max(tied, key=lambda path: _player_frame_key(board, player, path[-1]))

def card_value(card: str, player: Player, players: list[Player],
               board: HexBoard, unit: Unit, active_colors: set[str],
               occupied: set[Hex], profile: AIProfile) -> float:
    """Estimate the value of assigning a card to this unit this round."""
    if not unit.alive or unit.position is None:
        return -1e6
    dice_rate = 2 if card in ("QUICK_SHOT", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE") else 1
    shot = best_shot(board, player, players, unit, occupied, dice_rate)
    if card in ("SHOOT", "QUICK_SHOT", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE"):
        if shot:
            chance, _, _, dice = shot
            action_bonus = 1.0 if card == "QUICK_SHOT" else 0.0
            return profile.combat_weight * (4.0*chance + 0.15*dice + action_bonus)
        return -0.5
    if card == "GRENADE":
        if not any(owner.name != player.name and owner.living_units()
                   for owner in players):
            return -0.25
        # Grenades affect every unit, including allies and the thrower's own team.
        # Score expected enemy eliminations positively and friendly-fire risk negatively.
        best = -1e9
        for token in board.cells:
            if hex_distance(unit.position, token) > 4:
                continue
            expected_value = 0.0
            for owner in players:
                for victim in owner.living_units():
                    if victim.position is None:
                        continue
                    dice = sim.grenade_dice_for_target(token, victim.position)
                    if dice is None or board.grenade_wall_blocks(token, victim.position):
                        continue
                    line = sim.hex_line(token, victim.position)
                    cover = board.behind_cover(line)
                    miss_per_die = 0.5 if cover else (1.0 / 6.0)
                    success_per_die = 0.5 if cover else (5.0 / 6.0)
                    chance = 1.0 if dice == 0 else success_per_die ** dice
                    expected_value += chance if owner.name != player.name else -1.5 * chance
            best = max(best, expected_value)
        return profile.combat_weight * best * 2.0
    if card == "FLAG":
        return profile.scoring_weight * 2.0
    if card in ("THINK", "REST"):
        return profile.energy_weight * (5.0 if card == "THINK" else 3.0)
    if card in ("STEP", "WALK", "RUN", "DIVE"):
        steps = {"STEP":1, "WALK":1, "RUN":2, "DIVE":3}[card]
        if card == "DIVE":
            path = choose_dive_path(board, player, players, unit, occupied,
                                    active_colors, profile)
        else:
            path = choose_move(board, player, players, unit, occupied, steps,
                               active_colors, profile)
        if not path:
            return -0.25
        dest = path[-1]
        evaluate_position = _make_position_evaluator(
            profile, board, player, players, active_colors, player.energy)
        before = evaluate_position(unit.position)
        after = evaluate_position(dest)
        return after - before + (0.25 if card == "STEP" else 0.0)
    if card.startswith("ABILITY_"):
        ability = card.removeprefix("ABILITY_")
        if unit.ability is not None:
            return -2.0
        # Favor abilities that complement the profile and current position.
        preference = {
            "ACCURACY": profile.combat_weight,
            "DODGE": profile.safety_weight,
            "FAST": profile.scoring_weight,
            "SMART": profile.energy_weight,
            "SNEAKY": profile.safety_weight,
            "STAMINA": profile.energy_weight,
        }
        return preference.get(ability, 0.0) * 1.5
    return 0.0

def choose_action(player: Player, players: list[Player], board: HexBoard,
                  available_cards: list[str], active_colors: set[str],
                  profile: AIProfile) -> Decision:
    occupied = occupied_cells(players)
    best = None
    for unit in player.living_units():
        for card in available_cards:
            score = card_value(card, player, players, board, unit,
                               active_colors, occupied, profile)
            decision = Decision(card, unit.number, unit.position, score,
                                f"{profile.name} policy: estimated utility {score:.2f}")
            if best is None or decision.score > best.score:
                best = decision
    if best is None:
        return Decision("REST", None, None, 0.0, "No living units available")
    return best

def choose_bid(profile: AIProfile, energy: int, slot_card_counts: list[int],
               current_bids: dict[int, int], desired_value: float = 5.0):
    """Choose (slot_number, bid_value) using the actual bidding-board structure.

    There is one slot per player (2–6 slots depending on game size). Each slot
    awards its printed number of cards; bid values are selected from the 13
    printed values 0,1,2,3,5,7,9,12,15,19,23,27,32. An occupied slot can only
    be taken with a higher bid. Returns None if no legal bid is affordable.
    """
    bid_values = [0, 1, 2, 3, 5, 7, 9, 12, 15, 19, 23, 27, 32]
    candidates = []
    for slot_number, card_count in enumerate(slot_card_counts, start=1):
        minimum = current_bids.get(slot_number, -1)
        legal = [v for v in bid_values if v > minimum and v <= energy]
        if not legal:
            continue
        # More cards are valuable; early slots act sooner. Aggressive policies
        # accept a later slot and spend more, strategic policies preserve energy.
        slot_value = card_count * (0.8 + profile.scoring_weight * 0.2)
        slot_value += (len(slot_card_counts) - slot_number) * 0.12 * profile.safety_weight
        spend_cap = min(energy, int(max(0, desired_value) * (0.5 + profile.aggression * 0.5)))
        affordable = [v for v in legal if v <= spend_cap]
        bid = max(affordable) if affordable else min(legal)
        utility = slot_value - bid * (0.05 + (1.0 - profile.aggression) * 0.08)
        candidates.append((utility, -bid, -slot_number, slot_number, bid))
    if not candidates:
        return None
    best = max(candidates)
    return best[3], best[4]

def make_test_players(board: HexBoard, colors=("blue","green","red","orange"),
                      units_each=4):
    players=[]
    for i,color in enumerate(colors):
        p=Player(f"AI_{color}",color)
        # Unit numbers must follow the player's own home-relative frame, not
        # global axial-coordinate order, so mirrored starting zones map 1:1.
        starts=sorted(board.starting_spaces[color], key=lambda pos: _player_frame_key(board,p,pos))
        p.units=[Unit(p.name,n+1,starts[n]) for n in range(units_each)]
        players.append(p)
    return players

def load_keep_board(json_path: str) -> HexBoard:
    import json
    with open(json_path, encoding="utf-8") as f:
        data=json.load(f)
    id_to_hex={c["id"]:(c["q"],c["r"]) for c in data["cells"]}
    walls={edge_key(id_to_hex[a],id_to_hex[b])
           for w in data["walls"] for a,b in w["edge_ids"]}
    return HexBoard(
        cells=set(id_to_hex.values()),
        walls=walls,
        barrels={id_to_hex[x] for x in data["barrels"]},
        scoring_colors={id_to_hex[x]:color
                        for color,ids in data["scoring_spaces"].items()
                        for x in ids},
        starting_spaces={color:{id_to_hex[x] for x in ids}
                         for color,ids in data["starting_spaces"].items()}
    )

def run_policy_tests():
    board=load_keep_board(str(Path(__file__).with_name("keep_board_setup_v14.json")))
    players=make_test_players(board)
    assert len(players)==4 and all(len(p.units)==4 for p in players)
    assert len(occupied_cells(players))==16
    for profile in PROFILES.values():
        choice=choose_action(players[0],players,board,
                             ["RUN","SHOOT","GRENADE","THINK","FLAG"],
                             {"blue","green","red"},profile)
        assert choice.card in {"RUN","SHOOT","GRENADE","THINK","FLAG"}
        assert choice.unit_number is not None
    # Bid selector returns a slot and an affordable printed bid value.
    bid = choose_bid(BALANCED, energy=7, slot_card_counts=[1,2,2,3],
                     current_bids={2:3}, desired_value=6)
    assert bid is not None and bid[1] in [0,1,2,3,5,7,9,12,15,19,23,27,32] and bid[1] <= 7
    # Ensure movement planner never proposes a wall-crossing path.
    p=players[0]; u=p.units[0]
    path=choose_move(board,p,players,u,occupied_cells(players),2,
                     {"blue","green","red"},BALANCED)
    cur=u.position
    for nxt in path:
        assert board.can_step(cur,nxt,occupied_cells(players)-{u.position})
        cur=nxt
    return {
        "profiles_tested": list(PROFILES),
        "players": len(players),
        "units_per_player": 4,
        "occupied_start_spaces": len(occupied_cells(players)),
        "wall_legal_move_path": True,
        "bid_policy": "passed",
        "decision_policy": "passed"
    }

if __name__ == "__main__":
    print("AI policy v1.6:", run_policy_tests())
