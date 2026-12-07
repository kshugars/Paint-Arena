from __future__ import annotations
import itertools, json, os, random, time, csv, statistics
from pathlib import Path
import paint_arena_engine_v19 as engine
import paint_arena_sim_v16 as sim
import paint_arena_ai_v16 as ai
import paint_arena_competitive_v28 as v28
import paint_arena_external_agent_ledger as ledger
import paint_arena_external_agent_TempoAnchor as grok
import paint_arena_external_agent_vanguard_tempo as gemini_mod

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'corrected_10_agent_tournament'; OUT.mkdir(exist_ok=True)
COLORS=['red','blue','yellow','green']
UNIT_COUNTS={4:4}
LEGACY={x.lower():x for x in ai.PROFILES}
AGENTS=['Aggressive','Strategic','Balanced','Specialist','Defensive','Opportunistic','Energy Efficient','Ledger (Claude)','TempoAnchor (Grok)','Vanguard Tempo (Gemini)']
KEYS={a:a.lower() for a in AGENTS}
BASE=v28.calibrated.v26.base
CAL=v28.calibrated

def build_game(board_name, seed, rotation):
    file='bloom_board_setup_v1.json' if board_name=='Bloom' else 'keep_board_setup_v14.json'
    layout=sim.load_keep_layout_json(str(Path(__file__).resolve().parent/file))
    board=sim.HexBoard(cells=layout.cells,walls=layout.walls,barrels=layout.barrels,scoring_colors=layout.scoring_colors,starting_spaces=layout.starting_spaces)
    players=[]
    for color in COLORS:
        starts=board.starting_spaces[color]; hq=sum(q for q,_ in starts)/len(starts); hr=sum(r for _,r in starts)/len(starts)
        fq,fr=-hq,-hr; norm=(fq*fq+fr*fr)**0.5
        if norm<1e-9: fq,fr,norm=1.,0.,1.
        fq,fr=fq/norm,fr/norm; lq,lr=-fr,fq
        ordered=sorted(starts,key=lambda p:((p[0]-hq)*fq+(p[1]-hr)*fr,(p[0]-hq)*lq+(p[1]-hr)*lr))
        units=[sim.Unit(color.title(),i+1,ordered[i]) for i in range(4)]
        players.append(sim.Player(color.title(),color,energy=5,kill_track=0,respawn_track=32,ability_track=0,units=units))
    return engine.PaintArenaGame(board,players,first_player_index=0,rng=random.Random(seed))

def new_agent(name, seed):
    if name=='Ledger (Claude)': ledger.configure(seed=seed); return ('ledger',ledger,None)
    if name=='TempoAnchor (Grok)': grok.set_seed(seed); return ('grok',grok,None)
    if name=='Vanguard Tempo (Gemini)': return ('gemini',gemini_mod.VanguardTempo(),None)
    profile=ai.PROFILES[name.lower()]
    return ('legacy',None,profile)

def bid_call(agent, game, player):
    kind,obj,profile=agent
    if kind=='legacy': return CAL.choose_bid_for_player(game,player,profile)
    return obj.choose_bid_for_player(game,player)

def plan_call(agent, game, player):
    kind,obj,profile=agent
    if kind=='legacy': return BASE.make_competitive_plan(game,player,profile)
    if kind=='gemini': return obj.plan_actions(game,player)
    return obj.plan_actions_for_player(game,player)

def run_game(lineup, board, rotation, seed, timings):
    g=build_game(board,seed,rotation)
    # rotate agent-to-color mapping; preserve fixed board/color geometry
    assigned={COLORS[(i+rotation)%4]:lineup[i] for i in range(4)}
    agents={p.name:new_agent(assigned[p.color],seed+COLORS.index(p.color)*1009) for p in g.players}
    gem_names={p.name for p in g.players if agents[p.name][0]=='gemini'}
    if gem_names:
        for p in g.players:
            if p.name in gem_names: agents[p.name][1].install(g,gem_names)
    for rnd in range(8):
        g.begin_bidding(); guard=0
        while not g.bidding_complete():
            guard+=1
            if guard>500: raise RuntimeError('auction guard exceeded')
            placed={s.bidder for s in g.bid_slots.values() if s.bidder}
            p=next(p for p in g.bidding_order() if p.name not in placed)
            t=time.perf_counter(); choice=bid_call(agents[p.name],g,p); timings[assigned[p.color]]['bid'].append(time.perf_counter()-t)
            if choice is None: raise RuntimeError(f'no bid {p.name}/{assigned[p.color]}')
            g.place_bid(p.name,*choice)
        g.finalize_bidding()
        for p in g.players:
            t=time.perf_counter(); actions=plan_call(agents[p.name],g,p); timings[assigned[p.color]]['plan'].append(time.perf_counter()-t)
            g.plan(p.name,actions)
        g.start_execution(); g.execute_round_actions(); g.score_and_cleanup()
    if not g.game_over or g.round_index!=8: raise RuntimeError('incomplete game')
    standings=[]
    for rank,p in enumerate(g.standings(),1):
        standings.append({'agent':assigned[p.color],'color':p.color,'rank':rank,'points':p.points,'energy':p.energy,'kill_track':p.kill_track,'respawn_track':p.respawn_track,'ability_track':p.ability_track})
    winner=g.winner()
    return {'seed':seed,'board':board,'rotation':rotation,'lineup':list(lineup),'winner':assigned[winner.color] if winner else 'TIE','standings':standings}

def main():
    started=time.perf_counter(); results=[]
    timings={a:{'bid':[],'plan':[]} for a in AGENTS}
    # Balanced cyclic block design: 30 lineups; every pair meets exactly four times.
    base_blocks=[(0,1,2,4),(0,1,3,6),(0,1,4,6)]
    combos=[]
    for block in base_blocks:
        for shift in range(10):
            combos.append(tuple(AGENTS[(i+shift)%10] for i in block))
    total=len(combos)*2*4
    idx=0
    for ci,lineup in enumerate(combos):
        for board in ('Keep','Bloom'):
            for rot in range(4):
                idx+=1; seed=202612070000+ci*100+ (0 if board=='Keep' else 50)+rot
                rec=run_game(lineup,board,rot,seed,timings); results.append(rec)
                if idx%25==0:
                    (OUT/'progress.json').write_text(json.dumps({'completed':idx,'total':total,'elapsed':round(time.perf_counter()-started,1)},indent=2))
                    print(f'{idx}/{total} games',flush=True)
    rows=[]
    for a in AGENTS:
        appearances=[s for r in results for s in r['standings'] if s['agent']==a]
        wins=sum(r['winner']==a for r in results)
        rows.append({'agent':a,'games':len(appearances),'wins':wins,'win_rate':wins/len(appearances),'avg_rank':statistics.mean(s['rank'] for s in appearances),'avg_points':statistics.mean(s['points'] for s in appearances),'avg_energy':statistics.mean(s['energy'] for s in appearances),'avg_kill_track':statistics.mean(s['kill_track'] for s in appearances),'avg_ability_track':statistics.mean(s['ability_track'] for s in appearances)})
    rows.sort(key=lambda x:(-x['win_rate'],x['avg_rank']))
    (OUT/'games.json').write_text(json.dumps(results,indent=2))
    (OUT/'standings.json').write_text(json.dumps(rows,indent=2))
    timing_rows=[]
    for a,d in timings.items():
        for phase,vals in d.items():
            timing_rows.append({'agent':a,'phase':phase,'calls':len(vals),'mean_ms':statistics.mean(vals)*1000,'median_ms':statistics.median(vals)*1000,'p95_ms':sorted(vals)[int(.95*(len(vals)-1))]*1000,'total_seconds':sum(vals)})
    with (OUT/'processing_times.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=timing_rows[0].keys());w.writeheader();w.writerows(timing_rows)
    with (OUT/'standings.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    summary={'games':len(results),'lineups':len(combos),'boards':['Keep','Bloom'],'rotations':4,'games_per_agent':len([s for r in results for s in r['standings'] if s['agent']==AGENTS[0]]),'elapsed_seconds':time.perf_counter()-started,'standings':rows}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
