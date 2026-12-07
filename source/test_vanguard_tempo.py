"""Integration tests for the independent Vanguard Tempo adapter."""
from __future__ import annotations
from collections import Counter
import importlib
import json
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paint_arena_engine_v19 as engine
import paint_arena_external_agent_vanguard_tempo as vanguard
sim = engine.sim

ROOT = os.path.dirname(HERE)
UNIT_COUNTS = {2: 5, 3: 5, 4: 4, 5: 3, 6: 3}

def make_board(board_name):
    file_name = "bloom_board_setup_v1.json" if board_name == "bloom" else "keep_board_setup_v14.json"
    layout = sim.load_keep_layout_json(os.path.join(HERE, file_name))
    return sim.HexBoard(cells=layout.cells, walls=layout.walls, barrels=layout.barrels,
                        scoring_colors=layout.scoring_colors, starting_spaces=layout.starting_spaces)

def make_players(board, colors):
    players=[]
    for color in colors:
        name=color.title()
        starts=board.starting_spaces[color]
        count=UNIT_COUNTS[len(colors)]
        if len(starts)<count:
            raise ValueError(f"{color} has too few starting spaces")
        hq=sum(q for q,_ in starts)/len(starts); hr=sum(r for _,r in starts)/len(starts)
        fq,fr=-hq,-hr; norm=(fq*fq+fr*fr)**0.5
        if norm<1e-9: fq,fr,norm=1.0,0.0,1.0
        fq,fr=fq/norm,fr/norm; lq,lr=-fr,fq
        ordered=sorted(starts,key=lambda pos:((pos[0]-hq)*fq+(pos[1]-hr)*fr,
                                               (pos[0]-hq)*lq+(pos[1]-hr)*lr))
        units=[sim.Unit(name,i+1,ordered[i]) for i in range(count)]
        players.append(sim.Player(name,color,energy=5,units=units))
    return players

def play_round(game, agent):
    game.begin_bidding()
    queue=list(game.bidding_order())
    for player in queue:
        choice=agent.choose_bid_for_player(game,player)
        if choice is None:
            raise AssertionError(f"No legal bid for {player.name}")
        slot,bid=choice
        game.place_bid(player.name,slot,bid)
    assert game.bidding_complete()
    game.finalize_bidding()
    for player in game.players:
        agent.submit_plan(game,player)
    assert game.planning_complete()
    for player in game.players:
        actions=game.plans[player.name]
        assert len(actions)==game.action_count
        assert max(Counter(a.unit_number for a in actions).values())<=2
        available=Counter(sim.PLAYER_ACTION_DECK); available.update(game.bid_cards[player.name])
        used=Counter(a.card.upper() for a in actions)
        assert not (used-available)
    game.start_execution()
    game.execute_round_actions()
    game.score_and_cleanup()

class VanguardIntegrationTests(unittest.TestCase):
    def test_bid_values_and_slot_capacity_are_engine_native(self):
        self.assertEqual(tuple(engine.BID_VALUES),(0,1,2,3,5,7,9,12,15,19,23,27,32))
        for n in range(2,7):
            self.assertEqual(len(engine.slot_capacities(n)),n)
            self.assertEqual(sum(engine.slot_capacities(n)),2*n)

    def test_one_real_round_for_each_player_count_and_board(self):
        color_order=["blue","green","red","yellow","orange","white"]
        for board_name in ("keep","bloom"):
            for n in range(2,7):
                with self.subTest(board=board_name,players=n):
                    board=make_board(board_name)
                    colors=color_order[:n]
                    if n==2:
                        colors=["blue","green"]
                    players=make_players(board,colors)
                    game=engine.PaintArenaGame(board,players,rng=random.Random(20261205+n))
                    agent=vanguard.VanguardTempo()
                    agent.install(game)
                    play_round(game,agent)
                    self.assertEqual(game.round_index,1)
                    self.assertEqual(game.phase,"READY")

    def test_full_eight_round_game_keep_and_bloom(self):
        for board_name,colors in (("keep",["red","blue","yellow","green"]),
                                  ("bloom",["red","blue","yellow","green"])):
            with self.subTest(board=board_name):
                board=make_board(board_name)
                players=make_players(board,colors)
                game=engine.PaintArenaGame(board,players,rng=random.Random(44000+(board_name=="bloom")))
                agent=vanguard.VanguardTempo()
                agent.install(game)
                for _ in range(8):
                    if game.game_over:
                        break
                    play_round(game,agent)
                self.assertTrue(game.game_over)
                self.assertEqual(game.round_index,8)
                self.assertEqual(len(game.standings()),4)

    def test_mixed_seat_installation_leaves_other_ai_movement_unchanged(self):
        board=make_board("keep")
        players=make_players(board,["red","blue","yellow","green"])
        game=engine.PaintArenaGame(board,players,rng=random.Random(19))
        red=next(p for p in players if p.name=="Red")
        blue=next(p for p in players if p.name=="Blue")
        original_move=game._choose_move_path
        expected=original_move(blue,blue.units[0],"RUN")
        agent=vanguard.VanguardTempo()
        agent.install(game,{"Red"})
        actual=game._choose_move_path(blue,blue.units[0],"RUN")
        self.assertEqual(actual,expected)
        self.assertNotEqual(game._choose_move_path,original_move)

        game.begin_bidding()
        for bidder in game.bidding_order():
            slot,bid=agent.choose_bid_for_player(game,bidder)
            game.place_bid(bidder.name,slot,bid)
        game.finalize_bidding()
        for participant in players:
            if participant.name=="Red":
                agent.submit_plan(game,participant)
            else:
                game.plan(participant.name,engine.make_simple_plan(game,participant))
        game.start_execution()
        game.execute_round_actions()
        game.score_and_cleanup()
        self.assertEqual(game.phase,"READY")

    def test_installation_preserves_exact_engine_legality(self):
        board=make_board("bloom")
        players=make_players(board,["red","blue","yellow","green"])
        game=engine.PaintArenaGame(board,players,rng=random.Random(17))
        agent=vanguard.VanguardTempo()
        originals=(game._choose_move_path,game._available_shoot_targets,game._execute_action)
        agent.install(game)
        self.assertNotEqual(game._choose_move_path,originals[0])
        agent.uninstall(game)
        self.assertEqual(game._choose_move_path,originals[0])
        self.assertEqual(game._available_shoot_targets,originals[1])
        self.assertEqual(game._execute_action,originals[2])

if __name__=="__main__":
    unittest.main(verbosity=2)
