import sys,time,statistics,json,argparse
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--out',required=True);a=p.parse_args()
root=Path(a.root); src=root/'source';sys.path.insert(0,str(src))
import paint_arena_engine_v19 as engine, paint_arena_sim_v16 as sim, paint_arena_ai_v16 as ai
import paint_arena_competitive_v28 as v28
import paint_arena_external_agent_ledger as ledger, paint_arena_external_agent_TempoAnchor as grok, paint_arena_external_agent_vanguard_tempo as gemmod
BASE=v28.calibrated.v26.base; CAL=v28.calibrated
colors=['red','blue','yellow','green']
def make(boardname,seed):
 f='bloom_board_setup_v1.json' if boardname=='Bloom' else 'keep_board_setup_v14.json'; l=sim.load_keep_layout_json(str(src/f)); b=sim.HexBoard(cells=l.cells,walls=l.walls,barrels=l.barrels,scoring_colors=l.scoring_colors,starting_spaces=l.starting_spaces); ps=[]
 for c in colors:
  st=b.starting_spaces[c];hq=sum(x for x,y in st)/len(st);hr=sum(y for x,y in st)/len(st);fq,fr=-hq,-hr;n=(fq*fq+fr*fr)**.5
  if n<1e-9:fq,fr,n=1.,0.,1.
  fq,fr=fq/n,fr/n;lq,lr=-fr,fq;ordered=sorted(st,key=lambda z:((z[0]-hq)*fq+(z[1]-hr)*fr,(z[0]-hq)*lq+(z[1]-hr)*lr));us=[sim.Unit(c.title(),i+1,ordered[i]) for i in range(4)];ps.append(sim.Player(c.title(),c,energy=5,kill_track=0,respawn_track=32,ability_track=0,units=us))
 return engine.PaintArenaGame(b,ps,rng=__import__('random').Random(seed))
def make_agent(name,seed):
 if name=='Ledger (Claude)':ledger.configure(seed=seed);return ('external',ledger,None)
 if name=='TempoAnchor (Grok)':grok.set_seed(seed);return ('external',grok,None)
 if name=='Vanguard Tempo (Gemini)':return ('gemini',gemmod.VanguardTempo(),None)
 return ('legacy',None,ai.PROFILES[name.lower()])
def bid(ag,g,p):
 k,o,pr=ag;return CAL.choose_bid_for_player(g,p,pr) if k=='legacy' else o.choose_bid_for_player(g,p)
def plan(ag,g,p):
 k,o,pr=ag;return BASE.make_competitive_plan(g,p,pr) if k=='legacy' else (o.plan_actions(g,p) if k=='gemini' else o.plan_actions_for_player(g,p))
names=['Aggressive','Strategic','Balanced','Specialist','Defensive','Opportunistic','Energy Efficient','Ledger (Claude)','TempoAnchor (Grok)','Vanguard Tempo (Gemini)']
rows=[]
for board in ['Keep','Bloom']:
 for name in names:
  ag=make_agent(name,20261207);gb=make(board,2026120701);gb.begin_bidding();p0=gb.players[0]
  # warm-up
  bid(ag,gb,p0)
  bt=[]
  for i in range(12):
   t=time.perf_counter();bid(ag,gb,p0);bt.append(time.perf_counter()-t)
  gp=make(board,2026120701);gp.begin_bidding()
  for i,p1 in enumerate(gp.players):gp.place_bid(p1.name,i+1,0)
  gp.finalize_bidding();p1=gp.players[0]
  if ag[0]=='gemini':ag[1].install(gp,{p1.name})
  plan(ag,gp,p1)
  pt=[]
  for i in range(6):
   t=time.perf_counter();plan(ag,gp,p1);pt.append(time.perf_counter()-t)
  rows.append({'board':board,'agent':name,'bid_calls':len(bt),'bid_mean_ms':statistics.mean(bt)*1000,'bid_median_ms':statistics.median(bt)*1000,'bid_p95_ms':sorted(bt)[int(.95*(len(bt)-1))]*1000,'plan_calls':len(pt),'plan_mean_ms':statistics.mean(pt)*1000,'plan_median_ms':statistics.median(pt)*1000,'plan_p95_ms':sorted(pt)[int(.95*(len(pt)-1))]*1000})
Path(a.out).write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))
