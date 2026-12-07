"""Automated tests for the Ledger agent.

Run from any directory:
    PAINT_ARENA_SOURCE=/path/to/source python test_ledger.py
(or put the `source` directory on PYTHONPATH). Works with pytest too.
"""
import os, sys, random, hashlib, json, inspect
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("PAINT_ARENA_SOURCE") or next(
    (p for p in (os.path.join(HERE, "source"),
                 os.path.join(HERE, "PaintArena_AI_Consolidated", "source"))
     if os.path.isdir(p)), None)
if SRC and SRC not in sys.path:
    sys.path.insert(0, SRC)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import paint_arena_engine_v19 as engine
import paint_arena_external_agent_ledger as ledger

sim = engine.sim
BOARD_FILES = {"keep": "keep_board_setup_v14.json", "bloom": "bloom_board_setup_v1.json"}
COLORS = ["green", "blue", "red", "yellow", "orange", "white"]
UNITS = {2: 5, 3: 5, 4: 4, 5: 3, 6: 3}


def load_board(name):
    lay = sim.load_keep_layout_json(os.path.join(SRC, BOARD_FILES[name]))
    return sim.HexBoard(cells=lay.cells, walls=lay.walls, barrels=lay.barrels,
                        scoring_colors=lay.scoring_colors, starting_spaces=lay.starting_spaces)


def build_game(n, board_name="keep", seed=1, first=0):
    board = load_board(board_name)
    colors = COLORS[:n]
    players = []
    for i, color in enumerate(colors):
        p = sim.Player(color.title(), color, energy=5, kill_track=0, respawn_track=32,
                       ability_track=0, units=[])
        starts = sorted(board.starting_spaces[color])
        p.units = [sim.Unit(p.name, j + 1, starts[j]) for j in range(UNITS[n])]
        players.append(p)
    return engine.PaintArenaGame(board, players, rng=random.Random(seed), first_player_index=first)


def snapshot(game):
    """Hash of every piece of game state the agent must not change."""
    d = []
    b = game.board
    d.append(sorted(b.cells)); d.append(sorted(b.walls)); d.append(sorted(b.barrels))
    d.append(sorted(b.scoring_colors.items()))
    for p in game.players:
        d.append((p.name, p.energy, p.kill_track, p.respawn_track, p.ability_track, p.points,
                  [(u.number, u.position, u.ability, u.alive) for u in p.units],
                  len(p.respawn_zone), len(p.respawn_ready)))
    d.append((sorted(game.deck.items()), sorted(game.discard.items()), game.round_index,
              game.phase, game.rng.getstate()))
    d.append([(s.number, s.bidder, s.bid_value, tuple(s.cards)) for s in game.bid_slots.values()])
    d.append({k: list(v) for k, v in game.bid_cards.items()})
    return hashlib.sha256(repr(d).encode()).hexdigest()


PROFILE_FOR = {}   # player name -> profile (personality name) used by the test drivers


def random_bid(game, p, rng):
    legal = []
    for num, s in game.bid_slots.items():
        for b in engine.BID_VALUES:
            if b <= p.energy and (s.bidder is None or b > s.bid_value):
                legal.append((num, b))
    free = [x for x in legal if game.bid_slots[x[0]].bidder is None and x[1] == 0]
    return rng.choice(free) if free and rng.random() < .6 else rng.choice(legal)


def run_bidding(game, agent_names, rng, agent_bid=None):
    """Sequential open bidding until each player holds a distinct slot."""
    game.begin_bidding()
    guard = 0
    queue = list(game.bidding_order())
    while not game.bidding_complete():
        guard += 1
        assert guard < 500, "bidding did not converge"
        placed = {s.bidder for s in game.bid_slots.values() if s.bidder}
        waiting = [p for p in queue if p.name not in placed]
        p = waiting[0]
        if p.name in agent_names:
            r = ledger.choose_bid_for_player(game, p, PROFILE_FOR.get(p.name))
            assert r is not None, "agent returned None while a legal bid exists"
            slot, bid = r
            if agent_bid is not None:
                agent_bid.append((p.name, slot, bid, p.energy))
        else:
            slot, bid = random_bid(game, p, rng)
        game.place_bid(p.name, slot, bid)   # raises on any illegality
    game.finalize_bidding()


def check_plan_shape(game, p, plan):
    assert len(plan) == game.action_count
    assert all(isinstance(a, engine.PlannedAction) for a in plan)
    assert max(Counter(a.unit_number for a in plan).values()) <= 2
    avail = Counter(sim.PLAYER_ACTION_DECK); avail.update(game.bid_cards[p.name])
    assert not (Counter(a.card.upper() for a in plan) - avail)
    assert {a.unit_number for a in plan} <= {u.number for u in p.units}


def play_full_game(n, board_name, seed, agent_seats=(0,), opponents="simple", record=None,
                   profiles=None):
    """profiles: optional {seat_index: personality name} for agent seats."""
    game = build_game(n, board_name, seed)
    rng = random.Random(seed * 7 + 1)
    names = {game.players[i].name for i in agent_seats}
    PROFILE_FOR.clear()
    for seat, prof in (profiles or {}).items():
        PROFILE_FOR[game.players[seat].name] = prof
    for _ in range(8):
        run_bidding(game, names, rng)
        for p in game.players:
            if p.name in names:
                before = snapshot(game)
                plan = ledger.plan_actions_for_player(game, p, PROFILE_FOR.get(p.name))
                assert snapshot(game) == before, "agent mutated game state"
                check_plan_shape(game, p, plan)
            else:
                plan = engine.make_simple_plan(game, p)
            game.plan(p.name, plan)
        game.start_execution(); game.execute_round_actions(); game.score_and_cleanup()
    assert game.game_over
    return game


# ----------------------------------------------------------------------------
def test_import_and_interface():
    assert callable(ledger.choose_bid_for_player) and callable(ledger.plan_actions_for_player)
    sig = inspect.signature(ledger.choose_bid_for_player)
    assert list(sig.parameters)[:4] == ["game", "player", "profile", "current_player_slot"]
    assert list(inspect.signature(ledger.plan_actions_for_player).parameters)[:3] == ["game", "player", "profile"]
    d = ledger.get_agent_diagnostics(); json.dumps(d)


def test_bid_legality_all_player_counts_and_energies():
    rng = random.Random(5)
    count = 0
    for n in range(2, 7):
        for board in BOARD_FILES:
            for energy in (0, 1, 2, 4, 6, 13, 20, 32):
                game = build_game(n, board, seed=n * 10 + energy)
                for p in game.players:
                    p.energy = energy if p is game.players[0] else rng.choice([0, 3, 9, 20, 32])
                game.begin_bidding()
                # pre-occupy slots with random legal bids to force outbidding
                others = game.players[1:]
                rng.shuffle(others)
                for q in others[:max(0, n - 2)]:
                    num, b = random_bid(game, q, rng)
                    game.place_bid(q.name, num, b)
                me = game.players[0]
                r = ledger.choose_bid_for_player(game, me)
                assert r is not None
                slot, bid = r
                assert slot in game.bid_slots and bid in engine.BID_VALUES and bid <= me.energy
                s = game.bid_slots[slot]
                assert s.bidder is None or bid > s.bid_value
                game.place_bid(me.name, slot, bid)  # engine accepts
                count += 1
    assert count > 0


def test_bid_none_when_already_placed():
    game = build_game(3); game.begin_bidding()
    game.place_bid(game.players[0].name, 1, 0)
    assert ledger.choose_bid_for_player(game, game.players[0]) is None


def test_plan_legality_all_player_counts_and_boards():
    for n in range(2, 7):
        for board in BOARD_FILES:
            for seed in (1, 2):
                game = build_game(n, board, seed)
                rng = random.Random(seed)
                run_bidding(game, {game.players[0].name}, rng)
                p = game.players[0]
                plan = ledger.plan_actions_for_player(game, p)
                check_plan_shape(game, p, plan)
                game.plan(p.name, plan)   # engine validation


def test_full_games_vs_engine_baseline():
    results = []
    for n, board in ((2, "keep"), (3, "bloom"), (4, "keep"), (5, "bloom"), (6, "keep"), (2, "bloom"), (4, "bloom")):
        g = play_full_game(n, board, seed=100 + n)
        results.append((n, board, [(p.name, p.points) for p in g.standings()]))
    assert ledger.get_agent_diagnostics()["stats"]["fallbacks"] == 0, ledger.get_agent_diagnostics()["stats"]
    return results


def test_determinism():
    def run():
        ledger._HISTORY.clear()
        g = play_full_game(4, "keep", seed=77)
        return [(p.name, p.points, p.energy) for p in g.players], \
               [json.dumps(h.get("actions", h.get("chosen")), default=str) for h in ledger._HISTORY]
    assert run() == run()


def test_seed_config_changes_nothing_illegal():
    ledger.configure(seed=12345)
    try:
        play_full_game(3, "keep", seed=5)
    finally:
        ledger.configure(seed=0)


def test_no_rule_mutation_of_modules():
    before = {name: inspect.getsource(m) if hasattr(m, "__file__") else None
              for name, m in (("engine", engine), ("sim", sim))}
    play_full_game(2, "keep", seed=9)
    after = {name: inspect.getsource(m) for name, m in (("engine", engine), ("sim", sim))}
    assert before == after
    src = open(ledger.__file__).read()
    for banned in ("board.walls.", "board.cells.", ".points +=", ".score(", "kill_unit(",
                   "setattr(engine", "setattr(sim", "game.rng"):
        assert banned not in src, banned


def test_no_stdout_by_default(capsys=None):
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        play_full_game(2, "keep", seed=3)
    assert buf.getvalue() == ""


PERSONALITY_NAMES = list(ledger.PERSONALITIES)
PERSONALITIES_REG = ledger.PERSONALITIES


def test_six_personalities_registered():
    assert len(PERSONALITY_NAMES) == 6, PERSONALITY_NAMES
    assert PERSONALITY_NAMES[0] == "normal"
    for gone in ("collector", "auction_king", "gambler", "ledger"):
        assert gone not in PERSONALITIES_REG
    assert set(ledger.list_personalities()) == set(PERSONALITY_NAMES)
    json.dumps(ledger.get_agent_diagnostics())


def test_profile_resolution_forms():
    cfg = dict(ledger.CONFIG)
    assert ledger._resolve_personality("Rusher", cfg)[0] == "rusher"
    assert ledger._resolve_personality("Zone Holder", cfg)[0] == "zone_holder"
    assert ledger._resolve_personality("ledger", cfg)[0] == "normal"      # legacy alias
    assert ledger._resolve_personality("Normal", cfg)[0] == "normal"
    assert ledger._resolve_personality({"personality": "turtle"}, cfg)[0] == "turtle"
    class P:  # object with .name, like another AI's profile object
        name = "banker"
    assert ledger._resolve_personality(P(), cfg)[0] == "banker"
    assert ledger._resolve_personality("Balanced", cfg)[0] == "normal"   # unknown -> Normal
    assert ledger._resolve_personality(object(), cfg)[0] == "normal"
    assert ledger._resolve_personality({"personality": "rusher", "kill_mult": 9}, cfg)[1]["kill_mult"] == 9


def test_every_personality_bid_and_plan_legality():
    rng = random.Random(11)
    for name in PERSONALITY_NAMES:
        for n in (2, 3, 4, 5, 6):
            for board in BOARD_FILES:
                for energy in (0, 3, 13, 32):
                    game = build_game(n, board, seed=n + energy)
                    me = game.players[0]
                    me.energy = energy
                    game.begin_bidding()
                    for q in game.players[1:n - 1]:
                        num, b = random_bid(game, q, rng)
                        game.place_bid(q.name, num, b)
                    r = ledger.choose_bid_for_player(game, me, name)
                    assert r is not None
                    game.place_bid(me.name, *r)
                    for q in game.players:
                        if not any(s.bidder == q.name for s in game.bid_slots.values()):
                            free = next(k for k, s in game.bid_slots.items() if s.bidder is None)
                            game.place_bid(q.name, free, 0)
                    game.finalize_bidding()
                    plan = ledger.plan_actions_for_player(game, me, name)
                    check_plan_shape(game, me, plan)
                    game.plan(me.name, plan)


def test_every_personality_full_game_no_fallbacks_and_deterministic():
    before = ledger.get_agent_diagnostics()["stats"]["fallbacks"]
    for i, name in enumerate(PERSONALITY_NAMES):
        a = play_full_game(4, "keep" if i % 2 else "bloom", 300 + i, profiles={0: name})
        b = play_full_game(4, "keep" if i % 2 else "bloom", 300 + i, profiles={0: name})
        assert [(p.name, p.points, p.energy) for p in a.players] == \
               [(p.name, p.points, p.energy) for p in b.players], name
    assert ledger.get_agent_diagnostics()["stats"]["fallbacks"] == before


def test_mixed_personality_table_six_players():
    profs = dict(enumerate(PERSONALITY_NAMES))
    g = play_full_game(6, "keep", 555, agent_seats=tuple(range(6)), profiles=profs)
    assert g.game_over


def test_make_agent_functions():
    bid_fn, plan_fn = ledger.make_agent_functions("rusher")
    game = build_game(3)
    game.begin_bidding()
    r = bid_fn(game, game.players[0])
    game.place_bid(game.players[0].name, *r)
    assert ledger.LAST_DECISION["personality"] == "rusher"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            out = t()
            print("PASS", t.__name__, "" if out is None else json.dumps(out))
        except Exception as e:
            failed += 1
            import traceback; traceback.print_exc()
            print("FAIL", t.__name__, repr(e))
    print(f"{len(tests)-failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
