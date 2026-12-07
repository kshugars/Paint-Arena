"""Regression tests for the three independently authored agents.

Names retain provenance in all test output:
  Ledger (Claude), TempoAnchor (Grok), Vanguard Tempo (Gemini).
"""
from __future__ import annotations
import os, random, hashlib, unittest
from collections import Counter
from pathlib import Path
import paint_arena_engine_v19 as engine
import paint_arena_external_agent_ledger as claude
import paint_arena_external_agent_TempoAnchor as grok
import paint_arena_external_agent_vanguard_tempo as gemini
sim=engine.sim
HERE=Path(__file__).resolve().parent
COLORS=['red','blue','yellow','green','orange','white']
UNIT_COUNTS={2:5,3:5,4:4,5:3,6:3}
AGENT_LABELS={'claude':'Ledger (Claude)','grok':'TempoAnchor (Grok)','gemini':'Vanguard Tempo (Gemini)'}

def build_game(n=4, board_name='keep', seed=20261206):
    file='bloom_board_setup_v1.json' if board_name=='bloom' else 'keep_board_setup_v14.json'
    layout=sim.load_keep_layout_json(str(HERE/file))
    board=sim.HexBoard(cells=layout.cells,walls=layout.walls,barrels=layout.barrels,
                       scoring_colors=layout.scoring_colors,starting_spaces=layout.starting_spaces)
    players=[]
    for color in COLORS[:n]:
        starts=board.starting_spaces[color]
        hq=sum(q for q,_ in starts)/len(starts); hr=sum(r for _,r in starts)/len(starts)
        fq,fr=-hq,-hr; norm=(fq*fq+fr*fr)**0.5
        if norm<1e-9: fq,fr,norm=1.,0.,1.
        fq,fr=fq/norm,fr/norm; lq,lr=-fr,fq
        ordered=sorted(starts,key=lambda p:((p[0]-hq)*fq+(p[1]-hr)*fr,(p[0]-hq)*lq+(p[1]-hr)*lr))
        units=[sim.Unit(color.title(),i+1,ordered[i]) for i in range(UNIT_COUNTS[n])]
        players.append(sim.Player(color.title(),color,energy=5,kill_track=0,respawn_track=32,ability_track=0,units=units))
    return engine.PaintArenaGame(board,players,rng=random.Random(seed))

def state_hash(g):
    b=g.board
    data=(tuple(sorted(b.cells)),tuple(sorted(b.walls)),tuple(sorted(b.barrels)),tuple(sorted(b.scoring_colors.items())),
          g.round_index,g.phase,g.rng.getstate(),tuple((p.name,p.energy,p.points,p.kill_track,p.respawn_track,p.ability_track,
          tuple((u.number,u.position,u.ability,u.alive) for u in p.units),len(p.respawn_zone),len(p.respawn_ready)) for p in g.players),
          tuple((s.number,s.bidder,s.bid_value,tuple(s.cards)) for s in g.bid_slots.values()),
          tuple((k,tuple(v)) for k,v in g.bid_cards.items()))
    return hashlib.sha256(repr(data).encode()).hexdigest()

def make_agent(key, seed):
    if key=='claude':
        claude.configure(seed=seed)
        return claude
    if key=='grok':
        grok.set_seed(seed)
        return grok
    return gemini.VanguardTempo()

def bid(agent,key,g,p):
    return agent.choose_bid_for_player(g,p)

def plan(agent,key,g,p):
    if key=='gemini': return agent.submit_plan(g,p)
    return g.plan(p.name,agent.plan_actions_for_player(g,p))

def play_full(key, board, n=4, seed=20261206, mixed=False):
    g=build_game(n,board,seed)
    agents={}
    if mixed:
        keys=['claude','grok','gemini']+['baseline']*(n-3)
        for p,k in zip(g.players,keys):
            if k!='baseline': agents[p.name]=(k,make_agent(k,seed+len(agents)))
    else:
        a=make_agent(key,seed)
        for p in g.players: agents[p.name]=(key,a)
    if any(k=='gemini' for k,a in agents.values()):
        gem=next(a for k,a in agents.values() if k=='gemini')
        gem.install(g,{name for name,(k,a) in agents.items() if k=='gemini'})
    for _ in range(8):
        g.begin_bidding(); guard=0
        while not g.bidding_complete():
            guard+=1
            if guard>500: raise AssertionError('bidding exceeded safety limit')
            placed={s.bidder for s in g.bid_slots.values() if s.bidder}
            p=next(p for p in g.bidding_order() if p.name not in placed)
            if p.name in agents:
                k,a=agents[p.name]; choice=bid(a,k,g,p)
            else:
                # The one baseline seat in mixed tests takes the cheapest free slot.
                choice=None
                for slot in sorted(g.bid_slots.values(),key=lambda x:x.number):
                    if slot.bidder is None and p.energy>=0:
                        choice=(slot.number,0); break
                if choice is None:
                    for slot in sorted(g.bid_slots.values(),key=lambda x:x.number):
                        vals=[b for b in engine.BID_VALUES if b<=p.energy and b>(slot.bid_value if slot.bidder else -1)]
                        if vals: choice=(slot.number,vals[0]); break
            if choice is None: raise AssertionError(f'no bid for {p.name}')
            g.place_bid(p.name,*choice)
        g.finalize_bidding()
        for p in g.players:
            if p.name in agents:
                before=state_hash(g)
                k,a=agents[p.name]
                actions=a.plan_actions(g,p) if k=='gemini' else a.plan_actions_for_player(g,p)
                assert state_hash(g)==before, f'{p.name} mutated game state while deciding'
            else:
                actions=engine.make_simple_plan(g,p)
            g.plan(p.name,actions)
        g.start_execution();g.execute_round_actions();g.score_and_cleanup()
    assert g.game_over and g.round_index==8
    return g

class ExternalAgentIntegrationTests(unittest.TestCase):
    def test_imports_and_public_interfaces(self):
        for key,agent in [('claude',claude),('grok',grok),('gemini',gemini)]:
            with self.subTest(agent=AGENT_LABELS[key]):
                self.assertTrue(callable(agent.choose_bid_for_player))
                if key=='gemini': self.assertTrue(callable(agent.plan_player))
                else: self.assertTrue(callable(agent.plan_actions_for_player))

    def test_bid_and_plan_legality_both_boards_all_player_counts(self):
        for key in ('claude','grok','gemini'):
            for board in ('keep','bloom'):
                for n in range(2,7):
                    with self.subTest(agent=AGENT_LABELS[key],board=board,players=n):
                        g=build_game(n,board,seed=1000+n)
                        a=make_agent(key,2026+n)
                        if key=='gemini': a.install(g)
                        g.begin_bidding()
                        p=g.bidding_order()[0]
                        choice=bid(a,key,g,p)
                        self.assertIsNotNone(choice)
                        self.assertIn(choice[0],g.bid_slots)
                        self.assertIn(choice[1],engine.BID_VALUES)
                        self.assertLessEqual(choice[1],p.energy)
                        g.place_bid(p.name,*choice)
                        # Plan checks are made after every player has a slot.
                        occupied={p.name for p in g.players if any(s.bidder==p.name for s in g.bid_slots.values())}
                        while not g.bidding_complete():
                            q=next(q for q in g.bidding_order() if q.name not in occupied)
                            sl=next(s for s in sorted(g.bid_slots.values(),key=lambda x:x.number) if s.bidder is None)
                            g.place_bid(q.name,sl.number,0);occupied.add(q.name)
                        g.finalize_bidding()
                        for q in g.players:
                            if key=='gemini': plan(a,key,g,q)
                            else:
                                acts=a.plan_actions_for_player(g,q)
                                self.assertEqual(len(acts),g.action_count)
                                self.assertTrue(all(isinstance(x,engine.PlannedAction) for x in acts))
                                self.assertLessEqual(max(Counter(x.unit_number for x in acts).values()),2)
                                avail=Counter(sim.PLAYER_ACTION_DECK);avail.update(g.bid_cards[q.name])
                                self.assertFalse(Counter(x.card.upper() for x in acts)-avail)
                                g.plan(q.name,acts)

    def test_six_complete_single_agent_games(self):
        for key in ('claude','grok','gemini'):
            for board in ('keep','bloom'):
                with self.subTest(agent=AGENT_LABELS[key],board=board):
                    g=play_full(key,board,n=4,seed=20261206+len(key)+len(board))
                    self.assertEqual(len(g.standings()),4)

    def test_mixed_game_all_three_external_agents_and_baseline(self):
        for board in ('keep','bloom'):
            with self.subTest(board=board):
                g=play_full('mixed',board,n=4,seed=20261230+len(board),mixed=True)
                self.assertTrue(g.game_over)
                self.assertEqual(g.round_index,8)

    def test_ui_exposes_provenance_labels(self):
        ui=(HERE/'paint_arena_web_ui_v1.py').read_text(encoding='utf-8')
        for label in AGENT_LABELS.values(): self.assertIn(label,ui)
        self.assertIn('ledger_claude',ui);self.assertIn('tempoanchor_grok',ui);self.assertIn('vanguard_tempo',ui)

if __name__=='__main__': unittest.main(verbosity=2)
