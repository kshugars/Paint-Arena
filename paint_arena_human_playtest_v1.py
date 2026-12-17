"""Paint Arena human playtest mode v1.

Adds one interactive human seat to the frozen v2.8 competitive AI without
modifying the v2.8 policy or the underlying game engine. The human chooses
bids, card-to-unit assignments, movement paths, shot targets, and grenade
placements. AI opponents continue using the v2.8 calibrated bidder and planner.

Run from this directory:
    python paint_arena_human_playtest_v1.py
"""
from __future__ import annotations

from collections import Counter, deque
from pathlib import Path
import json
import random
import sys
import tempfile
import types

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import paint_arena_competitive_v28 as v28

# v2.8 delegates to the calibrated v2.7/v2.6 bidder and v2.5 beam planner.
CALIBRATED = v28.calibrated
V26 = CALIBRATED.v26
BASE = V26.base
ENGINE = BASE.engine
SIM = BASE.sim
PROFILES = V26.PROFILES

HUMAN_NAME = "You"
HUMAN_COLOR = "blue"
AI_SEATS = [("red", "aggressive"), ("yellow", "strategic"), ("green", "balanced")]


def _ask_int(prompt: str, allowed: set[int] | None = None, minimum: int | None = None,
             maximum: int | None = None) -> int:
    while True:
        raw = input(prompt).strip()
        try:
            value = int(raw)
        except ValueError:
            print("Please enter a whole number.")
            continue
        if allowed is not None and value not in allowed:
            print(f"Choose one of: {', '.join(map(str, sorted(allowed)))}")
            continue
        if minimum is not None and value < minimum:
            print(f"Enter a value of at least {minimum}.")
            continue
        if maximum is not None and value > maximum:
            print(f"Enter a value no greater than {maximum}.")
            continue
        return value


def _ask_yes_no(prompt: str, default: bool = True) -> bool:
    suffix = "[Y/n]" if default else "[y/N]"
    while True:
        raw = input(f"{prompt} {suffix}: ").strip().lower()
        if not raw:
            return default
        if raw in {"y", "yes"}:
            return True
        if raw in {"n", "no"}:
            return False
        print("Please answer y or n.")


def _coord(pos):
    return f"({pos[0]},{pos[1]})"


def show_status(game, round_no: int | None = None):
    if round_no is None:
        round_no = game.round_index + 1
    print("\n" + "=" * 72)
    print(f"ROUND {round_no}  |  PHASE: {game.phase}")
    print("=" * 72)
    for p in game.players:
        units = []
        for u in p.units:
            if u.position is None:
                state = "RESPAWN READY" if u in p.respawn_ready else "off board"
            else:
                state = _coord(u.position)
            ability = f" / {u.ability}" if u.ability else ""
            units.append(f"U{u.number} {state}{ability}")
        tag = " (YOU)" if p.name == HUMAN_NAME else f" ({game.ai_profiles[p.name].name})"
        print(f"{p.name}{tag}: {p.points} VP | Energy {p.energy} | "
              f"K/R/A {p.kill_track}/{p.respawn_track}/{p.ability_track}")
        print("  " + " | ".join(units))


def show_board(game):
    """Compact coordinate board listing; keeps the CLI dependency-free."""
    print("\nBoard units (axial coordinates):")
    rows = []
    for p in game.players:
        for u in p.living_units():
            if u.position is not None:
                rows.append((p.color.upper(), u.number, u.position))
    for color, number, pos in sorted(rows, key=lambda x: (x[2][1], x[2][0], x[0], x[1])):
        terrain = game.board.scoring_colors.get(pos)
        marker = f" scoring:{terrain}" if terrain else ""
        barrel = " barrel" if pos in game.board.barrels else ""
        print(f"  {color} U{number}: {_coord(pos)}{marker}{barrel}")
    print(f"  Board has {len(game.board.cells)} playable spaces; walls and barrels are fixed terrain.")


def _human_bid(game, player):
    affordable = [(slot.number, b) for slot in game.bid_slots.values()
                  for b in ENGINE.BID_VALUES
                  if b > (slot.bid_value if slot.bidder else -1) and b <= player.energy]
    if not affordable:
        raise RuntimeError(f"{player.name} cannot afford any legal bid. The auction cannot continue.")
    print(f"\n{player.name}, choose your bidding slot. Energy: {player.energy}")
    for slot in sorted(game.bid_slots.values(), key=lambda s: s.number):
        owner = slot.bidder or "unclaimed"
        bid = "—" if slot.bid_value is None else str(slot.bid_value)
        print(f"  Slot {slot.number}: capacity {slot.capacity}, cards {slot.cards}; "
              f"{owner}, current bid {bid}")
    while True:
        slot_no = _ask_int("Slot number: ", allowed=set(game.bid_slots))
        slot = game.bid_slots[slot_no]
        floor = slot.bid_value if slot.bidder else -1
        legal = [b for b in ENGINE.BID_VALUES if b > floor and b <= player.energy]
        if not legal:
            print("You cannot afford a legal bid for that slot. Choose another slot.")
            continue
        print(f"Legal bids: {legal}")
        bid = _ask_int("Bid amount: ", allowed=set(legal))
        return slot_no, bid


def run_human_auction(game, profiles, rng):
    game.begin_bidding()
    game._v26_profiles = dict(profiles)
    queue = list(game.bidding_order())
    turns = 0
    while not game.bidding_complete():
        turns += 1
        if turns > 200:
            raise RuntimeError("Auction exceeded 200 bids; stopping rather than corrupting the game.")
        if not queue:
            queue = [p for p in game.bidding_order()
                     if not any(s.bidder == p.name for s in game.bid_slots.values())]
        player = queue.pop(0)
        if any(s.bidder == player.name for s in game.bid_slots.values()):
            continue
        if player.name == HUMAN_NAME:
            slot_no, bid = _human_bid(game, player)
        else:
            choice = CALIBRATED.choose_bid_for_player(game, player, profiles[player.name])
            if choice is None:
                raise RuntimeError(f"{player.name} cannot afford any available slot.")
            slot_no, bid = choice
            print(f"{player.name} ({profiles[player.name].name}) bids {bid} on slot {slot_no}.")
        displaced = game.bid_slots[slot_no].bidder
        game.place_bid(player.name, slot_no, bid)
        if displaced:
            print(f"  {displaced} was outbid and must bid again.")
            queue.append(game.by_name[displaced])
    game.finalize_bidding()
    print("\nAuction result:")
    for slot in sorted(game.bid_slots.values(), key=lambda s: s.number):
        print(f"  Slot {slot.number}: {slot.bidder}, paid {slot.bid_value}, cards {slot.cards}")
    return turns


def _all_movement_paths(game, unit, card):
    if unit.position is None or not unit.alive:
        return []
    steps = {"WALK": 2 if unit.ability == "FAST" else 1,
             "RUN": 2, "DIVE": 3, "STEP": 1,
             "MOVE_AND_SHOOT": 1, "SHOOT_AND_MOVE": 1}.get(card, 0)
    if getattr(game,"faster_movement",False) and card!="STEP": steps+=1
    if not steps:
        return []
    occupied = game.occupied() - {unit.position}
    paths = [[]]
    if card == "DIVE":
        for direction in SIM.HEX_DIRECTIONS:
            path, cur = [], unit.position
            for _ in range(steps):
                nxt = SIM.hex_add(cur, direction)
                if not game.board.can_step(cur, nxt, occupied):
                    break
                path.append(nxt)
                cur = nxt
            if path:
                paths.append(path)
        return paths
    queue = deque([(unit.position, [])])
    while queue:
        pos, path = queue.popleft()
        if len(path) >= steps:
            continue
        for nxt in SIM.neighbors(pos):
            if nxt in path or nxt == unit.position or not game.board.can_step(pos, nxt, occupied):
                continue
            new_path = path + [nxt]
            paths.append(new_path)
            queue.append((nxt, new_path))
    # A move must cover the maximum legal distance. Keep all equally long
    # routes so the player can choose direction, but never offer a shorter move.
    max_length = max((len(path) for path in paths), default=0)
    return sorted((path for path in paths if len(path) == max_length), key=lambda p: p)


def _prompt_human_move(game, player, unit, card):
    paths = _all_movement_paths(game, unit, card)
    if not paths or not paths[0]:
        print("No movement is available; resolve any remaining part of the action.")
        return []
    print(f"\n{card} for U{unit.number} at {_coord(unit.position)}. Choose a maximum-distance legal path:")
    for i, path in enumerate(paths, 1):
        label = "stay" if not path else " -> ".join(_coord(x) for x in path)
        print(f"  {i}. {label}")
    choice = _ask_int("Path number: ", allowed=set(range(1, len(paths) + 1)))
    return list(paths[choice - 1])


def _prompt_human_shot(game, player, unit, dice_rate, excluded=None):
    candidates = game._available_shoot_targets(player, unit, dice_rate, excluded)
    if not candidates:
        print(f"No legal shot for U{unit.number}.")
        return None
    print(f"\nChoose a target for {player.name} U{unit.number} (shot rate {dice_rate}):")
    for i, (chance, _, _, enemy, target) in enumerate(candidates, 1):
        cover = "; cover" if game.board.behind_cover(game.board.shooting_line(unit.position, target.position)) else ""
        print(f"  {i}. {enemy.name} U{target.number} at {_coord(target.position)} "
              f"(estimated hit chance {chance:.0%}{cover})")
    choice = _ask_int("Target number (a legal target must be selected): ",
                       allowed=set(range(1, len(candidates) + 1)))
    _, _, _, enemy, target = candidates[choice - 1]
    return enemy.name, target.number


def _prompt_grenade(game, unit):
    candidates = sorted(game.board.grenade_reachable_positions(unit.position))
    print(f"\nChoose grenade token for U{unit.number}; range is at most 4 walkable spaces.")
    print("Enter q,r, or press Enter to throw at your own position.")
    while True:
        raw = input(f"Grenade token [default {_coord(unit.position)}]: ").strip()
        if not raw:
            return unit.position
        try:
            q, r = (int(x.strip()) for x in raw.split(","))
            pos = (q, r)
        except Exception:
            print("Use coordinate format q,r, such as 2,-1.")
            continue
        if pos not in candidates:
            print("That token is outside range or not on the board.")
            continue
        return pos


def install_human_decision_hooks(game):
    """Override only this match instance's decision prompts, never engine source."""
    original_move = game._choose_move_path
    original_shoot = game._shoot
    original_execute = game._execute_action

    def choose_move_path(this, player, unit, card):
        if player.name == HUMAN_NAME:
            return _prompt_human_move(this, player, unit, card)
        return original_move(player, unit, card)

    def shoot(this, player, unit, target_name=None, target_no=None, dice_rate=1, excluded=None):
        if player.name != HUMAN_NAME:
            return original_shoot(player, unit, target_name, target_no, dice_rate, excluded)
        selected = _prompt_human_shot(this, player, unit, dice_rate, excluded)
        if selected is None:
            return None
        return original_shoot(player, unit, selected[0], selected[1], dice_rate, excluded)

    def execute_action(this, player, action):
        if player.name == HUMAN_NAME and action.card.upper() == "GRENADE":
            unit = this._unit(player, action.unit_number)
            if unit.alive and unit.position is not None and unit not in player.respawn_ready:
                action.grenade_token = _prompt_grenade(this, unit)
        return original_execute(player, action)

    game._choose_move_path = types.MethodType(choose_move_path, game)
    game._shoot = types.MethodType(shoot, game)
    game._execute_action = types.MethodType(execute_action, game)


def human_plan(game, player):
    available = Counter(SIM.PLAYER_ACTION_DECK)
    available.update(game.bid_cards[player.name])
    remaining = available.copy()
    counts = Counter()
    actions = []
    print(f"\nPLAN {game.action_count} actions. Assign no more than 2 actions to each unit.")
    print("Available cards:")
    for card, count in sorted(remaining.items()):
        print(f"  {card}: {count}")
    for i in range(game.action_count):
        print(f"\nAction {i + 1}/{game.action_count} | remaining cards: "
              + ", ".join(f"{c} x{n}" for c, n in sorted(remaining.items()) if n))
        card_options = sorted(c for c, n in remaining.items() if n > 0)
        for j, card in enumerate(card_options, 1):
            print(f"  {j}. {card}")
        card_index = _ask_int("Choose card: ", allowed=set(range(1, len(card_options) + 1)))
        card = card_options[card_index - 1]
        eligible = [u for u in player.units if counts[u.number] < 2]
        print("Eligible units:")
        for u in eligible:
            pos = _coord(u.position) if u.position is not None else "off board"
            if u in player.respawn_ready:
                pos = "RESPAWN READY (assigned action will respawn this unit)"
            print(f"  U{u.number}: {pos}; ability={u.ability or 'none'}; assigned={counts[u.number]}")
        unit_no = _ask_int("Assign to unit number: ", allowed={u.number for u in eligible})
        actions.append(ENGINE.PlannedAction(card, unit_no))
        remaining[card] -= 1
        if remaining[card] <= 0:
            del remaining[card]
        counts[unit_no] += 1
    game.plan(player.name, actions)
    print("\nYour plan is locked in:")
    for i, action in enumerate(actions, 1):
        print(f"  {i}. {action.card} -> U{action.unit_number}")


def _ai_plan(game, player, profile):
    player._ai_round = game.round_index + 1
    actions = BASE.make_competitive_plan(game, player, profile)
    game.plan(player.name, actions)
    print(f"{player.name} ({profile.name}) submitted its plan.")


def save_game_log(game, seed, output_path):
    events = []
    for event in game.events:
        events.append({"phase": event.phase, "player": event.player,
                       "detail": event.detail, "data": event.data})
    standings = [{"player": p.name, "color": p.color, "points": p.points,
                  "energy": p.energy, "kill_track": p.kill_track,
                  "respawn_track": p.respawn_track, "ability_track": p.ability_track}
                 for p in game.standings()]
    winner = game.winner() if game.game_over else None
    payload = {"seed": seed, "human_player": HUMAN_NAME, "ai_version": "2.8",
               "profiles": {p.name: game.ai_profiles[p.name].name for p in game.players if p.name != HUMAN_NAME},
               "rounds_completed": game.round_index,
               "status": "complete" if game.game_over else "in_progress",
               "winner": winner.name if winner else ("TIE" if game.game_over else None),
               "standings": standings, "events": events}
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return output_path


def play_human_game(seed: int = 20261204, log_dir: str = "playtest_logs"):
    rng = random.Random(seed)
    layout = SIM.load_keep_layout_json(str(HERE / "keep_board_setup_v14.json"))
    board = SIM.HexBoard(cells=layout.cells, walls=layout.walls, barrels=layout.barrels,
                         scoring_colors=layout.scoring_colors, starting_spaces=layout.starting_spaces)
    colors = [HUMAN_COLOR] + [color for color, _ in AI_SEATS]
    names = [HUMAN_NAME, "Red", "Yellow", "Green"]
    players = ENGINE.make_players(board, colors, names)
    profiles = {p.name: PROFILES[profile] for p, (_, profile) in zip(players[1:], AI_SEATS)}
    game = ENGINE.PaintArenaGame(board, players, rng=rng)
    game.ai_profiles = profiles
    game.card_value_log = []
    game.plan_diagnostic_log = []
    install_human_decision_hooks(game)

    print("\nPAINT ARENA — HUMAN PLAYTEST v1")
    print("Human: Blue | AI: Red Aggressive, Yellow Strategic, Green Balanced")
    print("Rules engine and AI policy are unchanged; this adds human decision input only.")
    print(f"Seed: {seed}")

    for _ in range(8):
        show_status(game)
        show_board(game)
        print("\nBIDDING")
        run_human_auction(game, profiles, rng)
        print("\nPLANNING")
        for p in players:
            if p.name == HUMAN_NAME:
                human_plan(game, p)
            else:
                _ai_plan(game, p, profiles[p.name])
        game.start_execution()
        print("\nEXECUTION — actions resolve in bidding-slot order, one per pass.")
        game.execute_round_actions()
        print("\nROUND SCORING")
        game.score_and_cleanup()
        show_status(game, game.round_index)
        checkpoint = Path(log_dir) / f"human_playtest_seed_{seed}.json"
        save_game_log(game, seed, checkpoint)
        print(f"Round checkpoint saved: {checkpoint}")
        if game.game_over:
            break
        if not _ask_yes_no("Continue to the next round?", True):
            print("Game stopped after this round. The completed-round event log has been saved.")
            return {"status": "in_progress", "rounds_completed": game.round_index, "log": str(checkpoint)}

    print("\nFINAL STANDINGS")
    for i, p in enumerate(game.standings(), 1):
        tie = p.energy + p.kill_track + p.respawn_track + p.ability_track
        print(f"{i}. {p.name}: {p.points} VP (tiebreak total {tie})")
    winner = game.winner()
    print(f"Winner: {winner.name if winner else 'Tie'}")
    path = Path(log_dir) / f"human_playtest_seed_{seed}.json"
    saved = save_game_log(game, seed, path)
    print(f"\nDetailed event log saved to: {saved}")
    return {"winner": winner.name if winner else "TIE", "standings": game.standings(), "log": str(saved)}



def integration_test():
    """Run a complete scripted human-seat game to verify the interactive hooks."""
    original = {name: globals()[name] for name in
                ("_human_bid", "human_plan", "_prompt_human_move",
                 "_prompt_human_shot", "_prompt_grenade", "_ask_yes_no")}

    def scripted_bid(game, player):
        options = []
        for slot in game.bid_slots.values():
            floor = slot.bid_value if slot.bidder else -1
            legal = [b for b in ENGINE.BID_VALUES if b > floor and b <= player.energy]
            if legal:
                options.append((0 if slot.bidder is None else 1, slot.bid_value or -1,
                                slot.number, legal[0]))
        if not options:
            raise RuntimeError("Scripted human seat has no legal bid")
        empty_first, _, slot_no, bid = min(options)
        return slot_no, bid

    def scripted_plan(game, player):
        available = Counter(SIM.PLAYER_ACTION_DECK)
        available.update(game.bid_cards[player.name])
        cards = list(available.elements())
        counts = Counter()
        actions = []
        for card in cards[:game.action_count]:
            eligible = [u.number for u in player.units if counts[u.number] < 2]
            unit_no = min(eligible, key=lambda n: (counts[n], n))
            counts[unit_no] += 1
            actions.append(ENGINE.PlannedAction(card, unit_no))
        game.plan(player.name, actions)

    def scripted_move(game, player, unit, card):
        paths = _all_movement_paths(game, unit, card)
        return max(paths, key=lambda p: (len(p), tuple(p))) if paths else []

    def scripted_shot(game, player, unit, dice_rate, excluded=None):
        candidates = game._available_shoot_targets(player, unit, dice_rate, excluded)
        if not candidates:
            return None
        _, _, _, enemy, target = candidates[0]
        return enemy.name, target.number

    try:
        globals()["_human_bid"] = scripted_bid
        globals()["human_plan"] = scripted_plan
        globals()["_prompt_human_move"] = scripted_move
        globals()["_prompt_human_shot"] = scripted_shot
        globals()["_prompt_grenade"] = lambda game, unit: unit.position
        globals()["_ask_yes_no"] = lambda *args, **kwargs: True
        with tempfile.TemporaryDirectory(prefix="paint_arena_human_test_") as tmp:
            result = play_human_game(seed=20261205, log_dir=tmp)
            payload = json.loads(Path(result["log"]).read_text(encoding="utf-8"))
            assert payload["status"] == "complete"
            assert payload["rounds_completed"] == 8
            assert payload["ai_version"] == "2.8"
            assert len(payload["standings"]) == 4
            return {"status": "passed", "human_controlled_seat": "Blue",
                    "ai_version": "2.8", "rounds_completed": 8,
                    "event_count": len(payload["events"]), "winner": payload["winner"]}
    finally:
        globals().update(original)


def self_test():
    """Noninteractive integration check: imports v2.8 and completes a full AI game."""
    result = v28.play_game(colors=("red", "blue", "yellow", "green"),
                           profile_names=("aggressive", "strategic", "balanced", "balanced"),
                           seed=20261204)
    assert result["rounds"] == 8, result["rounds"]
    assert len(result["standings"]) == 4
    return {"status": "passed", "baseline": "v2.8", "ai_only_control_rounds": result["rounds"],
            "winner": result["winner"], "standings": result["standings"]}


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        print(json.dumps(self_test(), indent=2))
    elif "--integration-test" in sys.argv:
        print(json.dumps(integration_test(), indent=2))
    else:
        seed = 20261204
        if "--seed" in sys.argv:
            i = sys.argv.index("--seed")
            seed = int(sys.argv[i + 1])
        play_human_game(seed=seed)
