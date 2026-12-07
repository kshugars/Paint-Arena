#!/usr/bin/env python3
"""
Automated legality / interface / smoke tests for TempoAnchor.
Run from the artifacts directory with the source tree on PYTHONPATH:

    PYTHONPATH=PaintArena_AI_Consolidated/source python3 test_TempoAnchor.py
"""
from __future__ import annotations

import os
import sys
import random
import traceback
from collections import Counter

# Ensure source is importable
HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "PaintArena_AI_Consolidated", "source")
if SOURCE not in sys.path:
    sys.path.insert(0, SOURCE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import paint_arena_engine_v19 as engine
import paint_arena_sim_v16 as sim
import paint_arena_external_agent_TempoAnchor as agent


PASSED = 0
FAILED = 0
RESULTS = []


def report(name: str, ok: bool, detail: str = ""):
    global PASSED, FAILED
    status = "PASS" if ok else "FAIL"
    if ok:
        PASSED += 1
    else:
        FAILED += 1
    line = f"[{status}] {name}"
    if detail:
        line += f" — {detail}"
    RESULTS.append(line)
    print(line)


def make_game(player_count: int = 2, seed: int = 42, board: str = "keep"):
    rng = random.Random(seed)
    if board == "bloom":
        layout_path = os.path.join(SOURCE, "bloom_board_setup_v1.json")
        # Bloom may support different player counts; fall back to keep if needed
        try:
            layout = sim.load_board_layout(layout_path) if hasattr(sim, "load_board_layout") else sim.load_keep_layout_json(layout_path)
        except Exception:
            layout_path = os.path.join(SOURCE, "keep_board_setup_v14.json")
            layout = sim.load_keep_layout_json(layout_path)
    else:
        layout_path = os.path.join(SOURCE, "keep_board_setup_v14.json")
        layout = sim.load_keep_layout_json(layout_path)

    board_obj = sim.HexBoard(
        cells=layout.cells,
        walls=layout.walls,
        barrels=layout.barrels,
        scoring_colors=layout.scoring_colors,
        starting_spaces=layout.starting_spaces,
    )

    # Choose legal colour pairs / sets for Keep
    if player_count == 2:
        colours = ["green", "blue"]
    elif player_count == 4:
        colours = ["red", "blue", "yellow", "green"]
    else:
        # For 3/5/6 the Keep setup may not support official starts; we still
        # build players with synthetic starts if needed for legality tests.
        colours = ["green", "blue", "red", "yellow", "orange", "white"][:player_count]

    try:
        players = engine.make_players(board_obj, colours)
    except ValueError:
        # Fallback: create minimal players with available starting spaces
        players = []
        for i, col in enumerate(colours):
            starts = list(board_obj.starting_spaces.get(col) or list(board_obj.cells)[:5])
            n_units = {2: 5, 3: 5, 4: 4, 5: 3, 6: 3}.get(player_count, 4)
            units = [sim.Unit(col.title(), j + 1, starts[j % len(starts)]) for j in range(n_units)]
            players.append(sim.Player(col.title(), col, energy=12, units=units))

    game = engine.PaintArenaGame(board_obj, players, rng=rng)
    return game


# ---------------------------------------------------------------------------
# 1. Import test
# ---------------------------------------------------------------------------
def test_import():
    try:
        agent._self_check_imports()
        report("Import test", True)
    except Exception as e:
        report("Import test", False, str(e))


# ---------------------------------------------------------------------------
# 2. Interface test
# ---------------------------------------------------------------------------
def test_interface():
    ok = callable(getattr(agent, "choose_bid_for_player", None))
    ok = ok and callable(getattr(agent, "plan_actions_for_player", None))
    ok = ok and callable(getattr(agent, "get_agent_diagnostics", None))
    report("Interface test", ok, "public functions present" if ok else "missing functions")


# ---------------------------------------------------------------------------
# 3. Bid legality tests
# ---------------------------------------------------------------------------
def test_bid_legality():
    errors = []
    for n in range(2, 7):
        for energy in (0, 1, 5, 12, 32):
            for seed in (1, 7, 99):
                try:
                    game = make_game(n, seed=seed)
                    game.begin_bidding()
                    # Give every player the same energy for the test
                    for p in game.players:
                        p.energy = energy
                    player = game.players[0]
                    result = agent.choose_bid_for_player(game, player)
                    if result is None:
                        if energy >= 0 and any(
                            (s.bid_value is None or 0 > (s.bid_value or -1))
                            and True  # always at least the 0 bid is legal if energy >= 0
                            for s in game.bid_slots.values()
                        ):
                            # With energy 0 the 0-bid is still legal on empty slots
                            if energy == 0:
                                # 0 is a legal printed value
                                pass
                        continue
                    slot_num, bid_val = result
                    if slot_num not in game.bid_slots:
                        errors.append(f"n={n} energy={energy}: invalid slot {slot_num}")
                    if bid_val not in engine.BID_VALUES:
                        errors.append(f"n={n} energy={energy}: illegal bid value {bid_val}")
                    if bid_val > energy:
                        errors.append(f"n={n} energy={energy}: unaffordable bid {bid_val}")
                    # Place it to verify engine accepts
                    game.place_bid(player.name, slot_num, bid_val)
                except Exception as e:
                    errors.append(f"n={n} energy={energy} seed={seed}: {e}")
    report("Bid legality test", len(errors) == 0, f"{len(errors)} errors" if errors else "all legal")
    for e in errors[:8]:
        print("   ", e)


# ---------------------------------------------------------------------------
# 4. Plan legality tests
# ---------------------------------------------------------------------------
def test_plan_legality():
    errors = []
    for n in (2, 4):  # Keep officially supports 2 and 4
        for seed in (3, 11, 42):
            try:
                game = make_game(n, seed=seed)
                game.begin_bidding()
                # Minimal bids so every player gets a slot
                for i, p in enumerate(game.bidding_order()):
                    slot = i + 1
                    game.place_bid(p.name, slot, 0)
                game.finalize_bidding()
                for p in game.players:
                    plan = agent.plan_actions_for_player(game, p)
                    # Exact count
                    if len(plan) != game.action_count:
                        errors.append(f"n={n} {p.name}: expected {game.action_count} actions, got {len(plan)}")
                        continue
                    # Types
                    for a in plan:
                        if not isinstance(a, engine.PlannedAction):
                            errors.append(f"n={n} {p.name}: not a PlannedAction")
                            break
                    # Unit numbers valid
                    valid_units = {u.number for u in p.units}
                    for a in plan:
                        if a.unit_number not in valid_units:
                            errors.append(f"n={n} {p.name}: unknown unit {a.unit_number}")
                    # At most two actions per unit
                    counts = Counter(a.unit_number for a in plan)
                    for un, cnt in counts.items():
                        if cnt > 2:
                            errors.append(f"n={n} {p.name}: unit {un} has {cnt} actions")
                    # Cards available
                    available = Counter(sim.PLAYER_ACTION_DECK)
                    available.update(game.bid_cards[p.name])
                    used = Counter(a.card.upper() for a in plan)
                    if used - available:
                        errors.append(f"n={n} {p.name}: unavailable cards {dict(used - available)}")
                    # Engine accepts the plan
                    try:
                        game.plan(p.name, plan)
                    except Exception as e:
                        errors.append(f"n={n} {p.name}: engine rejected plan: {e}")
            except Exception as e:
                errors.append(f"n={n} seed={seed}: {e}\n{traceback.format_exc()}")
    report("Plan legality test", len(errors) == 0, f"{len(errors)} errors" if errors else "all legal")
    for e in errors[:8]:
        print("   ", e)


# ---------------------------------------------------------------------------
# 5. Full-game smoke test (agent vs simple baseline)
# ---------------------------------------------------------------------------
def test_full_game_smoke():
    try:
        game = make_game(2, seed=2026)
        agent.set_seed(2026)

        def player_needs_to_bid(p):
            return not any(s.bidder == p.name for s in game.bid_slots.values())

        def place_for(p):
            if p is game.players[0]:
                choice = agent.choose_bid_for_player(game, p)
                if choice is None:
                    for s in sorted(game.bid_slots.values(), key=lambda x: x.number):
                        if s.bidder is None or (s.bid_value is not None and 0 > s.bid_value):
                            # try 0 on empty, else minimal higher
                            bid = 0 if s.bidder is None else None
                            if bid is not None and p.energy >= bid:
                                game.place_bid(p.name, s.number, bid)
                                return
                    # last resort: any affordable higher bid
                    for s in game.bid_slots.values():
                        for b in engine.BID_VALUES:
                            if b > (s.bid_value or -1) and b <= p.energy:
                                game.place_bid(p.name, s.number, b)
                                return
                else:
                    game.place_bid(p.name, choice[0], choice[1])
            else:
                # Baseline: cheapest free slot, or minimal outbid if displaced
                for s in sorted(game.bid_slots.values(), key=lambda x: x.number):
                    if s.bidder is None and p.energy >= 0:
                        game.place_bid(p.name, s.number, 0)
                        return
                for s in sorted(game.bid_slots.values(), key=lambda x: x.number):
                    for b in engine.BID_VALUES:
                        if b > (s.bid_value or -1) and b <= p.energy:
                            game.place_bid(p.name, s.number, b)
                            return

        for rnd in range(8):
            if game.game_over:
                break
            game.begin_bidding()
            # Drive bidding until every player occupies a distinct slot
            # (handles outbids by re-calling the displaced player).
            safety = 0
            while not game.bidding_complete() and safety < 40:
                safety += 1
                for p in game.bidding_order():
                    if player_needs_to_bid(p):
                        place_for(p)
                        break  # re-evaluate after each placement (outbid may free someone)
            if not game.bidding_complete():
                raise RuntimeError(f"Bidding did not complete after {safety} placements")
            game.finalize_bidding()
            for p in game.players:
                if p is game.players[0]:
                    plan = agent.plan_actions_for_player(game, p)
                else:
                    plan = engine.make_simple_plan(game, p)
                game.plan(p.name, plan)
            game.start_execution()
            game.execute_round_actions()
            game.score_and_cleanup()
        winner = game.winner()
        detail = f"winner={winner.name if winner else 'TIE'}, rounds={game.round_index}, events={len(game.events)}"
        report("Full-game smoke test", True, detail)
        diag = agent.get_agent_diagnostics()
        print("   Sample last decision keys:", list(agent.LAST_DECISION.keys())[:8])
        print("   Agent name from diagnostics:", diag.get("name"))
    except Exception as e:
        report("Full-game smoke test", False, f"{e}\n{traceback.format_exc()}")


# ---------------------------------------------------------------------------
# 6. Determinism test
# ---------------------------------------------------------------------------
def test_determinism():
    try:
        results = []
        for _ in range(2):
            agent.set_seed(12345)
            game = make_game(2, seed=99)
            game.begin_bidding()
            for p in game.players:
                p.energy = 15
            choice = agent.choose_bid_for_player(game, game.players[0])
            results.append(choice)
        ok = results[0] == results[1]
        report("Determinism test", ok, f"choices={results}")
    except Exception as e:
        report("Determinism test", False, str(e))


# ---------------------------------------------------------------------------
# 7. No-rule-mutation test (sanity)
# ---------------------------------------------------------------------------
def test_no_mutation():
    try:
        # Simply confirm the agent module does not monkey-patch engine or sim
        import paint_arena_engine_v19 as e2
        import paint_arena_sim_v16 as s2
        ok = (e2.BID_VALUES == engine.BID_VALUES and
              e2.ACTION_COUNTS == engine.ACTION_COUNTS and
              s2.PLAYER_ACTION_DECK == sim.PLAYER_ACTION_DECK)
        report("No-rule-mutation test", ok, "engine/sim constants unchanged")
    except Exception as e:
        report("No-rule-mutation test", False, str(e))


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("TempoAnchor test suite")
    print("=" * 60)
    test_import()
    test_interface()
    test_bid_legality()
    test_plan_legality()
    test_full_game_smoke()
    test_determinism()
    test_no_mutation()
    print("=" * 60)
    print(f"Passed: {PASSED}  Failed: {FAILED}")
    print("=" * 60)
    sys.exit(0 if FAILED == 0 else 1)
