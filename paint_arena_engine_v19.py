"""
Paint Arena full-round engine v1.9.

Implements all eight rounds, player-count-specific bidding slots with 13 legal
bid values, planning limits, pass-based
execution, user-confirmed scoring, cleanup, and end-game tie-breaking.
The AI policy is intentionally simple; the rules engine is deterministic apart
from shuffled cards and combat dice (both seedable).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple, Any
from collections import Counter
import random, os, json, importlib.util

HERE=os.path.dirname(os.path.abspath(__file__))
spec=importlib.util.spec_from_file_location("paint_arena_sim_v16",os.path.join(HERE,"paint_arena_sim_v16.py"))
sim=importlib.util.module_from_spec(spec); spec.loader.exec_module(sim)

BID_VALUES=[0,1,2,3,5,7,9,12,15,19,23,27,32]
# For an N-player setup, the board is oriented to expose N slots. The first
# slot awards one card, the final slot three, and intermediate slots two.
def slot_capacities(player_count:int):
 # Two-player games use 1 card in slot 1 and 2 cards in slot 2.
 # With 3+ players, the first slot has 1, middle slots 2, and final slot 3.
 if player_count==2: return [1,2]
 return [1]+[2]*max(0,player_count-2)+[3]
ACTION_COUNTS={2:8,3:8,4:7,5:6,6:5}
# Keep-family round 7 scoring: Blue is 5 VP and Green is 4 VP.
# Board 1 layouts (Tree/Funnel/Spark) carry their own scoring schedule in JSON.
KEEP_FAMILY_ROUND_SEVEN={"blue":5,"green":4}
ROUND_SCORING={
 1:{}, 2:{"green":2,"blue":2,"red":3}, 3:{"blue":3},
 4:{"green":3}, 5:{"red":3}, 6:{"blue":4,"red":5},
 7:KEEP_FAMILY_ROUND_SEVEN, 8:{"green":4,"red":5}
}
SPECIAL_AWARDS={4:[3],6:[4,1],8:[5,2,1]}

@dataclass
class BidSlot:
 number:int
 capacity:int
 cards:List[str]=field(default_factory=list)
 bidder:Optional[str]=None
 bid_value:Optional[int]=None

@dataclass
class PlannedAction:
 card:str
 unit_number:int
 target_player:Optional[str]=None
 target_unit_number:Optional[int]=None
 path:List[sim.Hex]=field(default_factory=list)
 grenade_token:Optional[sim.Hex]=None
 targets:List[Tuple[str,int]]=field(default_factory=list)
 card_source:Optional[str]=None
 respawn_position:Optional[sim.Hex]=None

@dataclass
class RoundEvent:
 phase:str; player:Optional[str]; detail:str; data:Dict[str,Any]=field(default_factory=dict)

class PaintArenaGame:
 def __init__(self,board:sim.HexBoard,players:List[sim.Player],bid_slots:Optional[List[BidSlot]]=None,*,first_player_index:int=0,rng:Optional[random.Random]=None):
  if not 2<=len(players)<=6: raise ValueError("Paint Arena supports 2–6 players")
  self.board=board; self.players=players; self.by_name={p.name:p for p in players}
  self.round_scoring=getattr(board,"round_scoring",None) or ROUND_SCORING
  self.special_awards={r:SPECIAL_AWARDS[r] for r in SPECIAL_AWARDS}
  if getattr(board,"special_rounds",None):
   self.special_awards={r:SPECIAL_AWARDS[r] for r in board.special_rounds if r in SPECIAL_AWARDS}
  n=len(players)
  default_slots=[BidSlot(i+1,cap) for i,cap in enumerate(slot_capacities(n))]
  self.bid_slots={s.number:s for s in (bid_slots or default_slots)}
  if set(self.bid_slots)!=set(range(1,n+1)): raise ValueError(f"The {n}-player bidding layout must contain {n} slots")
  self.first_player_index=first_player_index%len(players); self.rng=rng or random.Random()
  self.deck=Counter(sim.BIDDING_DECK); self.discard=Counter(); self.round_index=0; self.phase="SETUP"; self.game_over=False
  self.bid_cards={p.name:[] for p in players}; self.plans={p.name:[] for p in players}; self.events=[]; self.submitted_plans=set()
  self.action_count=ACTION_COUNTS[len(players)]
  expected_units={2:5,3:5,4:4,5:3,6:3}[len(players)]
  for p in players:
   if len(p.units)!=expected_units: raise ValueError(f"{len(players)} players requires {expected_units} units per player; {p.name} has {len(p.units)}")
   for u in p.units:
    if u.owner!=p.name: raise ValueError("Unit owner mismatch")
  self.execution_order=[]; self.action_cursor={p.name:0 for p in players}; self.execution_agents={}

 def log(self,phase,player,detail,**data): self.events.append(RoundEvent(phase,player,detail,data))
 def occupied(self): return {u.position for p in self.players for u in p.living_units() if u.position is not None}
 def _unit(self,p,n): return next(u for u in p.units if u.number==n)
 def _slot_for(self,name): return next(s.number for s in self.bid_slots.values() if s.bidder==name)
 def bidding_order(self):
  return self.players[self.first_player_index:]+self.players[:self.first_player_index]

 def begin_bidding(self):
  if self.game_over: raise RuntimeError("Game is over")
  self.phase="BIDDING"
  for slot in self.bid_slots.values(): slot.bidder=None; slot.bid_value=None; slot.cards=[]
  required=sum(slot.capacity for slot in self.bid_slots.values())
  if sum(self.deck.values())<required:
   self.deck.update(self.discard); self.discard.clear()
  for slot in sorted(self.bid_slots.values(),key=lambda x:x.number):
   for _ in range(slot.capacity):
    if not self.deck:
     self.deck.update(self.discard); self.discard.clear()
    if not self.deck: raise RuntimeError("Bidding deck and discard pile are both empty")
    card=self.rng.choice(list(self.deck.elements())); self.deck[card]-=1
    if self.deck[card]<=0: del self.deck[card]
    slot.cards.append(card)
  self.bid_cards={p.name:[] for p in self.players}; self.log("BIDDING",None,"Player-count bidding slots refreshed; each slot has 13 legal bid values")

 def place_bid(self,player_name:str,slot_number:int,bid_value:int):
  """Bid in one slot at a printed value; an occupied slot requires a higher bid."""
  if self.phase!="BIDDING": raise RuntimeError("Not in bidding phase")
  if player_name not in self.by_name or slot_number not in self.bid_slots: raise ValueError("Unknown player or slot")
  if bid_value not in BID_VALUES: raise ValueError(f"Bid must be one of the printed values: {BID_VALUES}")
  if any(s.bidder==player_name for s in self.bid_slots.values()):
   raise ValueError("Your bidding token is already placed; you bid again only if outbid")
  slot=self.bid_slots[slot_number]
  if slot.bidder is not None and bid_value<=slot.bid_value:
   raise ValueError("To outbid the current player, choose a higher printed bid value")
  if self.by_name[player_name].energy<bid_value: raise ValueError("Not enough energy to pay this bid")
  displaced=slot.bidder
  if displaced: self.log("BIDDING",displaced,"Outbid; token returned and player must bid again",slot=slot_number,previous_bid=slot.bid_value)
  slot.bidder=player_name; slot.bid_value=bid_value
  self.log("BIDDING",player_name,"Placed bidding token",slot=slot_number,bid=bid_value)
  return True

 def bidding_complete(self):
  owners=[s.bidder for s in self.bid_slots.values() if s.bidder is not None]
  return len(owners)==len(self.players) and len(set(owners))==len(self.players) and set(owners)==set(self.by_name)

 def finalize_bidding(self):
  if self.phase!="BIDDING" or not self.bidding_complete(): raise RuntimeError("Each player must occupy exactly one distinct bidding slot")
  for slot in self.bid_slots.values():
   if slot.bidder:
    p=self.by_name[slot.bidder]; p.spend_energy(slot.bid_value); self.bid_cards[p.name]=list(slot.cards)
    self.log("BIDDING",p.name,"Paid bid and acquired slot cards",slot=slot.number,bid=slot.bid_value,cards=list(slot.cards))
   else:
    # Unclaimed cards return to the draw pile rather than disappearing.
    self.deck.update(slot.cards)
  self.phase="PLANNING"

 def plan(self,player_name:str,actions:List[PlannedAction]):
  if self.phase!="PLANNING": raise RuntimeError("Not in planning phase")
  if player_name in self.submitted_plans: raise ValueError("Plan already submitted")
  p=self.by_name[player_name]; capacity=self.action_count
  if len(actions)!=capacity: raise ValueError(f"Exactly {capacity} actions must be planned; received {len(actions)}")
  counts=Counter(a.unit_number for a in actions)
  if any(n>2 for n in counts.values()): raise ValueError("A unit may receive at most two actions")
  valid={u.number for u in p.units}
  if any(a.unit_number not in valid for a in actions): raise ValueError("Unknown unit number")
  hand_remaining=Counter(sim.PLAYER_ACTION_DECK); bid_remaining=Counter(c.upper() for c in self.bid_cards[player_name])
  for action in actions:
   card=action.card.upper(); source=getattr(action,'card_source',None)
   if source is None: source='hand' if hand_remaining[card]>0 else 'bid'
   if source=='hand':
    if hand_remaining[card]<=0: raise ValueError(f"Plan uses unavailable hand card: {card}")
    hand_remaining[card]-=1
   elif source=='bid':
    if bid_remaining[card]<=0: raise ValueError(f"Plan uses unavailable bid card: {card}")
    bid_remaining[card]-=1
   else: raise ValueError(f"Unknown card source: {source}")
   action.card_source=source
  self.plans[player_name]=list(actions); self.submitted_plans.add(player_name)
  self.log("PLANNING",player_name,"Plan submitted",actions=len(actions))

 def planning_complete(self): return self.submitted_plans==set(self.by_name)
 def start_execution(self):
  if self.phase!="PLANNING" or not self.planning_complete(): raise RuntimeError("All players must submit plans")
  self.phase="EXECUTION"; self.execution_order=sorted(self.players,key=lambda p:self._slot_for(p.name)); self.action_cursor={p.name:0 for p in self.players}
  self.log("EXECUTION",None,"Execution started; actions resolve in bidding-slot order, one action per player per pass")

 def _spawn_if_ready(self,p,u,chosen_position=None):
  if u in p.respawn_ready:
   agent=getattr(self,'execution_agents',{}).get(p.name)
   if chosen_position is None and agent is not None:
    chosen_position=agent.choose_respawn_space(self,p,u)
   placed=sim.place_respawned_unit(p,u,self.board,self.occupied(),chosen_position=chosen_position)
   self.log("EXECUTION",p.name,"Respawn action consumed; unit placed" if placed else "Respawn action consumed; no starting space available",unit=u.number,placed=placed)
   return True
  return False

 def _available_shoot_targets(self,p,u,dice_rate,excluded=None):
  """Find legal opponent targets from the unit's position at execution time."""
  excluded=set(excluded or ())
  if u.position is None or not u.alive: return []
  occupied=self.occupied(); candidates=[]
  for enemy in self.players:
   if enemy.name==p.name: continue
   for target in enemy.living_units():
    if target.position is None or (enemy.name,target.number) in excluded: continue
    line=self.board.shooting_line(u.position,target.position)
    if line is None or self.board.shot_blocked_by_wall_or_unit(line,occupied): continue
    cover=self.board.behind_cover(line)
    if target.ability=="SNEAKY" and cover: continue
    between=max(0,len(line)-2)
    dice=sim.adjusted_shoot_dice(between*dice_rate,
        accuracy=u.ability=="ACCURACY",
        dodge=target.ability=="DODGE" and not cover)
    miss=0.5 if cover else (1.0/6.0)
    success_per_die=0.5 if cover else (5.0/6.0)
    chance=1.0 if dice==0 else success_per_die**dice
    # Prefer reliable shots, then shorter range and units carrying abilities.
    candidates.append((chance, -between, target.ability is not None, enemy, target))
  candidates.sort(key=lambda x:(x[0],x[1],x[2],self._player_frame_key(p,x[4].position),
                                  -x[4].number,x[3].color),reverse=True)
  return candidates

 def _sneaky_cover_blocks(self,p,u):
  blocked=[]
  if u.position is None: return blocked
  occupied=self.occupied()
  for enemy in self.players:
   if enemy.name==p.name: continue
   for target in enemy.living_units():
    if target.position is None or target.ability!="SNEAKY": continue
    line=self.board.shooting_line(u.position,target.position)
    if line is None or self.board.shot_blocked_by_wall_or_unit(line,occupied): continue
    barrel=self.board.cover_barrel(line)
    if barrel is not None:
     blocked.append({"target":f"{enemy.name}:{target.number}",
                     "target_position":target.position,"cover_barrel":barrel,
                     "shot_line":line})
  return blocked

 def _shoot(self,p,u,target_name=None,target_no=None,dice_rate=1,excluded=None):
  agent=getattr(self,'execution_agents',{}).get(p.name)
  if target_name is None and target_no is None and agent is not None:
   selected=agent.choose_shot_target(self,p,u,dice_rate,excluded)
   if selected is not None: target_name,target_no=selected
  candidates=self._available_shoot_targets(p,u,dice_rate,excluded)
  sneaky_blocked=self._sneaky_cover_blocks(p,u)
  if target_name is not None and target_no is not None:
   candidates=[x for x in candidates if x[3].name==target_name and x[4].number==target_no]
  if not candidates:
   self.log("EXECUTION",p.name,"No legal opponent target; shot unavailable",
            unit=u.number,shooter_position=u.position,dice_rate=dice_rate,
            sneaky_targets_blocked=sneaky_blocked)
   return None
  _,_,_,tp,target=candidates[0]
  shooter_position=u.position; target_position=target.position
  line=self.board.shooting_line(shooter_position,target_position)
  cover_barrel=self.board.cover_barrel(line)
  cover=cover_barrel is not None
  result,killed=sim.resolve_shoot(self.board,p,u,tp,target,self.occupied(),dice_per_open_space=dice_rate,rng=self.rng)
  blocked_face_caused_miss=(not result.hit and cover and "BLOCKED" in result.faces and "NO" not in result.faces)
  self.log("EXECUTION",p.name,"Shot resolved",unit=u.number,
           shooter_position=shooter_position,target=f"{tp.name}:{target.number}",
           target_position=target_position,shot_line=line,dice=result.dice_rolled,
           faces=result.faces,hit=result.hit,killed=killed,
           behind_cover=cover,cover_barrel=cover_barrel,
           blocked_face_caused_miss=blocked_face_caused_miss,
           sneaky_targets_blocked=sneaky_blocked)
  return (tp.name,target.number)

 def _player_frame_key(self,p,pos):
  starts=self.board.starting_spaces.get(p.color,set())
  if starts:
   hq=sum(x for x,_ in starts)/len(starts); hr=sum(y for _,y in starts)/len(starts)
  else: hq,hr=0.0,0.0
  fq,fr=-hq,-hr; norm=(fq*fq+fr*fr)**0.5
  if norm<1e-9: fq,fr,norm=1.0,0.0,1.0
  fq,fr=fq/norm,fr/norm; lq,lr=-fr,fq; q,r=pos
  return ((q-hq)*fq+(r-hr)*fr,(q-hq)*lq+(r-hr)*lr)

 def _choose_move_path(self,p,u,card):
  """Choose a longest legal path now, using the board as it exists at execution."""
  if u.position is None or not u.alive: return []
  agent=getattr(self,'execution_agents',{}).get(p.name)
  if agent is not None:
   return agent.choose_move_path(self,p,u,card)
  steps={"WALK":(2 if u.ability=="FAST" else 1),"RUN":2,"DIVE":3,"STEP":1,"MOVE_AND_SHOOT":1,"SHOOT_AND_MOVE":1}.get(card,0)
  if getattr(self,"faster_movement",False) and card in {"WALK","RUN","DIVE","MOVE_AND_SHOOT","SHOOT_AND_MOVE"}: steps+=1
  if not steps: return []
  occupied=self.occupied()-{u.position}; start=u.position
  if card=="DIVE":
   choices=[]
   for direction in sim.HEX_DIRECTIONS:
    path=[]; cur=start
    for _ in range(steps):
     nxt=sim.hex_add(cur,direction)
     if not self.board.can_step(cur,nxt,occupied): break
     path.append(nxt); cur=nxt
    if path: choices.append(path)
  else:
   frontier=[(start,[])]; seen={start}; choices=[[]]
   for pos,path in frontier:
    if len(path)>=steps: continue
    # Execution recomputes paths after earlier actions. Keep its BFS ordering
    # rotation-equivariant too; the planning evaluator alone is insufficient.
    for nxt in sorted(sim.neighbors(pos), key=lambda cell:self._player_frame_key(p,cell)):
     if nxt in seen or not self.board.can_step(pos,nxt,occupied): continue
     seen.add(nxt); np=path+[nxt]; choices.append(np); frontier.append((nxt,np))
  if not choices: return []
  max_len=max(map(len,choices)); choices=[path for path in choices if len(path)==max_len]
  round_no=self.round_index+1
  active=set(self.round_scoring.get(round_no,{}))
  scoring=[c for c,color in self.board.scoring_colors.items() if color in active]
  profile=getattr(self,"ai_profiles",{}).get(p.name)
  safety=getattr(profile,"safety_weight",0.8); scoring_weight=getattr(profile,"scoring_weight",1.0)
  scoring_values={2:{"green":2,"blue":2,"red":3},3:{"blue":3},4:{"green":3},5:{"red":3},6:{"blue":4,"red":5},7:{"green":4,"blue":5},8:{"green":4,"red":5}}
  def value(path):
   dest=path[-1] if path else start; color=self.board.scoring_colors.get(dest)
   score=0.0
   if color in active: score+=scoring_weight*(4+scoring_values.get(round_no,{}).get(color,0))
   if scoring:
    nearest=min(sim.hex_distance(dest,c) for c in scoring)
    score+=scoring_weight*(3-min(nearest,3))*0.6
   # Prepare for scoring colors in the next two rounds, weighted by actual VP value.
   for future in range(round_no+1,min(9,round_no+3)):
    pts=scoring_values.get(future,{})
    if color in pts: score+=scoring_weight*pts[color]*0.38/(future-round_no)
   # Penalize exposed lines of fire; reward barrel cover immediately before destination.
   exposed=0; covered=0
   occupied_now=self.occupied()-{u.position}
   for enemy_owner in self.players:
    if enemy_owner.name==p.name: continue
    for enemy in enemy_owner.living_units():
     if enemy.position is None: continue
     line=self.board.shooting_line(enemy.position,dest)
     if not line or self.board.shot_blocked_by_wall_or_unit(line,occupied_now): continue
     if len(line)>=2 and line[-2] in self.board.barrels: covered+=1
     else: exposed+=1
   score+=safety*(0.8*covered-0.55*exposed)
   return score
  scored=[(value(path),path) for path in choices]
  best=max(v for v,_ in scored)
  tied=[path for v,path in scored if abs(v-best)<1e-10]
  return max(tied,key=lambda path:self._player_frame_key(p,path[-1] if path else start))

 def _gain_ability(self,p,u,ability):
  if u.ability==ability: return
  had= u.ability is not None
  u.ability=ability
  if not had: p.ability_track=min(5,p.ability_track+1)
  self.log("EXECUTION",p.name,"Ability acquired",unit=u.number,ability=ability,replaced=had)

 def _execute_action(self,p,a):
  u=self._unit(p,a.unit_number)
  if self._spawn_if_ready(p,u,getattr(a,'respawn_position',None)): return
  if not u.alive or u.position is None:
   self.log("EXECUTION",p.name,"Skipped action: unit was eliminated this round",card=a.card,unit=u.number); return
  card=a.card.upper()
  try:
   if card in {"WALK","RUN","DIVE","STEP","MOVE_AND_SHOOT","SHOOT_AND_MOVE"}:
    if card=="SHOOT_AND_MOVE":
     self._shoot(p,u,None,None,2)
     path=self._choose_move_path(p,u,card)
     out=sim.resolve_move_card(self.board,p,u,card,path,self.occupied(),faster_movement=getattr(self,"faster_movement",False))
    else:
     path=self._choose_move_path(p,u,card)
     out=sim.resolve_move_card(self.board,p,u,card,path,self.occupied(),faster_movement=getattr(self,"faster_movement",False))
     if card=="MOVE_AND_SHOOT": self._shoot(p,u,None,None,2)
    self.log("EXECUTION",p.name,"Movement action resolved",card=card,unit=u.number,path=out.moved,energy_gained=out.energy_gained)
   elif card in {"REST","THINK"}:
    out=sim.resolve_gain_energy(p,u,3 if card=="REST" else 5,card); self.log("EXECUTION",p.name,"Energy gained",card=card,amount=out.energy_gained)
   elif card=="FLAG": sim.resolve_flag(p); self.log("EXECUTION",p.name,"Flag scored",points=2)
   elif card=="GRENADE":
    token=a.grenade_token if a.grenade_token is not None else u.position
    agent=getattr(self,'execution_agents',{}).get(p.name)
    if a.grenade_token is None and agent is not None:
     token=agent.choose_grenade_token(self,p,u) or token
    thrower_position=list(u.position) if u.position is not None else None
    target_positions={f"{pp.name}:{uu.number}":list(uu.position)
                      for pp in self.players for uu in pp.living_units()
                      if uu.position is not None}
    results=sim.resolve_grenade(self.board,p,u,token,self.by_name,self.occupied(),self.rng)
    details={k:{"hit":v.hit,"dice":v.dice_rolled,"faces":list(v.faces),
                "reason":v.reason,"position":target_positions.get(k)}
             for k,v in results.items()}
    self.log("EXECUTION",p.name,"Grenade resolved",token=token,
             results={k:v.hit for k,v in results.items()},details=details,
             thrower_position=thrower_position)
   elif card=="SHOOT": self._shoot(p,u,None,None,1)
   elif card=="QUICK_SHOT":
    first=self._shoot(p,u,None,None,2)
    if first is not None: self._shoot(p,u,None,None,2,excluded={first})
   elif card.startswith("ABILITY_"): self._gain_ability(p,u,card.split("_",1)[1])
   else: raise ValueError(f"Unsupported card {card}")
  except (ValueError,KeyError,StopIteration) as e:
   self.log("EXECUTION",p.name,"Action could not be completed",card=card,unit=u.number,error=str(e))

 def execute_round_actions(self):
  if self.phase!="EXECUTION": raise RuntimeError("Not in execution phase")
  pass_number=1
  while True:
   progressed=False
   for p in self.execution_order:
    i=self.action_cursor[p.name]
    if i<len(self.plans[p.name]): self._execute_action(p,self.plans[p.name][i]); self.action_cursor[p.name]+=1; progressed=True
   if not progressed: break
   positions={p.name:{u.number:u.position for u in p.units if u.position is not None} for p in self.players}
   self.log("EXECUTION",None,"Pass completed",pass_number=pass_number,positions=positions)
   pass_number+=1
  self.phase="SCORING"

 def score_round(self):
  if self.phase!="SCORING": raise RuntimeError("Not in scoring phase")
  rnd=self.round_index+1; awards=self.round_scoring.get(rnd,{})
  sim.score_scoring_spaces(self.players,self.board,set(awards),awards)
  if rnd in self.special_awards: sim.score_special_tracks(self.players,self.special_awards[rnd])
  self.log("SCORING",None,"Round points calculated; awaiting summary confirmation",round=rnd)

 def score_and_cleanup(self):
  if self.phase!="SCORING": raise RuntimeError("Not in scoring phase")
  rnd=self.round_index+1
  # Cleanup, respawn-zone reset, bid-card discard and round advance happen only
  # after the user acknowledges the round summary.
  # Killed this round become respawn-ready, but do not re-enter the board now.
  for p in self.players: sim.return_from_respawn(p,self.board,self.occupied())
  # Won bidding cards are discarded; unclaimed cards were returned to deck in finalize.
  for cards in self.bid_cards.values(): self.discard.update(cards)
  self.bid_cards={p.name:[] for p in self.players}; self.plans={p.name:[] for p in self.players}; self.submitted_plans.clear()
  for slot in self.bid_slots.values(): slot.bidder=None; slot.bid_value=None; slot.cards=[]
  self.first_player_index=(self.first_player_index+1)%len(self.players); self.round_index+=1
  self.log("SCORING_CLEANUP",None,"Round scoring and cleanup completed",round=self.round_index)
  if self.round_index>=8: self.game_over=True; self.phase="GAME_OVER"
  else: self.phase="READY"

 def standings(self):
  return sorted(self.players,key=lambda p:(p.points,p.energy+p.kill_track+p.respawn_track+p.ability_track),reverse=True)
 def winner(self):
  if not self.game_over: raise RuntimeError("Game is not over")
  ranked=self.standings(); top=(ranked[0].points,ranked[0].energy+ranked[0].kill_track+ranked[0].respawn_track+ranked[0].ability_track)
  tied=[p for p in ranked if (p.points,p.energy+p.kill_track+p.respawn_track+p.ability_track)==top]
  return tied[0] if len(tied)==1 else None

 def run_round(self,plans:Dict[str,List[PlannedAction]],bids:Dict[str,Tuple[int,int]]):
  self.begin_bidding()
  for p in self.bidding_order(): self.place_bid(p.name,bids[p.name][0],bids[p.name][1])
  if not self.bidding_complete(): raise RuntimeError("Provided bids do not occupy unique slots")
  self.finalize_bidding()
  for p in self.players: self.plan(p.name,plans[p.name])
  self.start_execution(); self.execute_round_actions(); self.score_and_cleanup()

def make_players(board:sim.HexBoard,colors:List[str],names:Optional[List[str]]=None):
 colors=[c.lower() for c in colors]
 n=len(colors)
 if n not in (2,4): raise ValueError("The Keep setup supports only 2 or 4 players")
 if len(set(colors)) != n: raise ValueError("Each player must use a different team color")
 if n==4 and set(colors)!={"red","blue","yellow","green"}:
  raise ValueError("Four-player Keep games must use red, blue, yellow, and green")
 opposing_pairs={frozenset(("green","blue")),frozenset(("red","yellow")),frozenset(("orange","white"))}
 if n==2 and frozenset(colors) not in opposing_pairs:
  raise ValueError("Two-player Keep games must use one opposing pair: green/blue, red/yellow, or orange/white")
 count=5 if n==2 else 4; names=names or [c.title() for c in colors]; out=[]
 for name,color in zip(names,colors):
  player=sim.Player(name,color,energy=5,kill_track=0,respawn_track=32,ability_track=0,units=[])
  starts=board.starting_spaces[color]
  hq=sum(x for x,_ in starts)/len(starts); hr=sum(y for _,y in starts)/len(starts)
  fq,fr=-hq,-hr; norm=(fq*fq+fr*fr)**0.5
  if norm<1e-9: fq,fr,norm=1.0,0.0,1.0
  fq,fr=fq/norm,fr/norm; lq,lr=-fr,fq
  def home_key(pos):
   q,r=pos; return ((q-hq)*fq+(r-hr)*fr,(q-hq)*lq+(r-hr)*lr)
  ordered=sorted(starts,key=home_key)
  player.units=[sim.Unit(name,i+1,ordered[i]) for i in range(count)]
  out.append(player)
 return out

def make_simple_plan(game:PaintArenaGame,p:sim.Player,profile:str="balanced"):
 """Conservative autonomous planner used for smoke tournaments, not a strong AI."""
 cards=list(sim.PLAYER_ACTION_DECK.elements())+list(game.bid_cards[p.name]); game.rng.shuffle(cards); cards=cards[:game.action_count]
 actions=[]; unit_ids=[u.number for u in p.units]
 per=Counter()
 for card in cards:
  eligible=[n for n in unit_ids if per[n]<2]
  if not eligible: break
  # Prefer active units; distribute actions to avoid leaving a unit unused.
  eligible.sort(key=lambda n:(game._unit(p,n).position is None,per[n],n))
  un=eligible[0]; per[un]+=1; u=game._unit(p,un)
  a=PlannedAction(card,un)
  if card in {"WALK","RUN","DIVE","STEP","MOVE_AND_SHOOT","SHOOT_AND_MOVE"} and u.position is not None:
   steps={"WALK":2 if u.ability=="FAST" else 1,"RUN":2,"DIVE":3,"STEP":1,"MOVE_AND_SHOOT":1,"SHOOT_AND_MOVE":1}[card]
   if getattr(game,"faster_movement",False) and card!="STEP": steps+=1
   occ=game.occupied()-{u.position}
   if card=="DIVE":
    options=[]
    for direction in sim.HEX_DIRECTIONS:
     path0=[]; cur=u.position
     for _ in range(steps):
      nxt=sim.hex_add(cur,direction)
      if not game.board.can_step(cur,nxt,occ): break
      path0.append(nxt); cur=nxt
     if path0: options.append((cur,path0))
   else:
    options=[(u.position,[])]
    frontier=[(u.position,[])]; seen={u.position}
    for pos,path0 in frontier:
     if len(path0)>=steps: continue
     for nxt in sim.neighbors(pos):
      if nxt not in seen and game.board.can_step(pos,nxt,occ):
       seen.add(nxt); np=path0+[nxt]; options.append((nxt,np)); frontier.append((nxt,np))
   if options:
    scoring=[c for c,col in game.board.scoring_colors.items() if col in getattr(game,'round_scoring',ROUND_SCORING).get(game.round_index+1,{})]
    max_reachable=max(len(path0) for _,path0 in options)
    longest=[item for item in options if len(item[1])==max_reachable]
    dest,path=max(longest,key=lambda item:(item[0] in scoring,-min([sim.hex_distance(item[0],x) for x in scoring],default=99)))
    a.path=path[:steps]
  elif card in {"SHOOT","MOVE_AND_SHOOT","SHOOT_AND_MOVE","QUICK_SHOT"} and u.position is not None:
   enemies=[(ep,eu) for ep in game.players if ep.name!=p.name for eu in ep.living_units()]
   targets=[]
   for ep,eu in enemies:
    line=game.board.shooting_line(u.position,eu.position)
    if line and not game.board.shot_blocked_by_wall_or_unit(line,game.occupied()) and not (eu.ability=="SNEAKY" and game.board.behind_cover(line)):
     targets.append((ep,eu))
   if targets:
    ep,eu=targets[0]
    if card=="QUICK_SHOT":
     other=next(((op,ou) for op,ou in targets if (op.name,ou.number)!=(ep.name,eu.number)),None)
     if other: a.targets=[(ep.name,eu.number),(other[0].name,other[1].number)]
    else: a.target_player=ep.name; a.target_unit_number=eu.number
  elif card=="GRENADE" and u.position is not None:
   a.grenade_token=u.position
  actions.append(a)
 return actions

def simulate_game(colors=("green","blue"),seed=1):
 layout=sim.load_keep_layout_json(os.path.join(HERE,"keep_board_setup_v14.json"))
 board=sim.HexBoard(cells=layout.cells,walls=layout.walls,barrels=layout.barrels,scoring_colors=layout.scoring_colors,starting_spaces=layout.starting_spaces)
 players=make_players(board,list(colors)); game=PaintArenaGame(board,players,rng=random.Random(seed))
 for rnd in range(8):
  game.begin_bidding()
  # A legal baseline bid: first N distinct slots at the minimum printed value.
  bid_slots=list(range(1,len(players)+1))
  for p,slot in zip(game.bidding_order(),bid_slots): game.place_bid(p.name,slot,0)
  game.finalize_bidding()
  for p in players: game.plan(p.name,make_simple_plan(game,p))
  game.start_execution(); game.execute_round_actions(); game.score_and_cleanup()
 return {"seed":seed,"rounds":game.round_index,"winner":game.winner().name if game.winner() else "TIE","standings":[{"player":p.name,"points":p.points,"energy":p.energy,"kill":p.kill_track,"respawn":p.respawn_track,"ability":p.ability_track,"track_tiebreak":p.energy+p.kill_track+p.respawn_track+p.ability_track} for p in game.standings()],"events":len(game.events)}

def smoke_tests():
 # Validate bidding slots/capacity and a complete 8-round autonomous game.
 result=simulate_game(("green","blue"),seed=731)
 assert result["rounds"]==8
 assert result["winner"] in {"Green","Blue","TIE"}
 # Special tie split: two players tied for first in round 8 split 5+2 => 3 each.
 ps=[sim.Player("A","blue",energy=10,kill_track=5,respawn_track=32,ability_track=1),
     sim.Player("B","green",energy=10,kill_track=5,respawn_track=32,ability_track=1),
     sim.Player("C","red",energy=0,kill_track=0,respawn_track=20,ability_track=0)]
 sim.score_special_tracks(ps,[5,2,1])
 assert ps[0].score_by_source["special_energy"]==3 and ps[1].score_by_source["special_energy"]==3
 assert ps[0].points==12 and ps[1].points==12 and ps[2].points==4
 # Bidding: an outbid player gets their token back and can win another slot.
 layout=sim.load_keep_layout_json(os.path.join(HERE,"keep_board_setup_v14.json"))
 board=sim.HexBoard(cells=layout.cells,walls=layout.walls,barrels=layout.barrels,scoring_colors=layout.scoring_colors,starting_spaces=layout.starting_spaces)
 bp=make_players(board,["green","blue"])
 bg=PaintArenaGame(board,bp,rng=random.Random(9)); bg.begin_bidding()
 bg.place_bid("Blue",1,1); bg.place_bid("Green",1,2)
 assert bg.bid_slots[1].bidder=="Green" and not any(x.bidder=="Blue" for x in bg.bid_slots.values())
 bg.place_bid("Blue",2,0); assert bg.bidding_complete()
 assert [bg.bid_slots[i].capacity for i in (1,2)]==[1,2]
 # Elimination removes ability immediately; end-of-round return only makes the
 # unit respawn-ready, and its next assigned action places it on a free start.
 owner=bp[0]; victim=bp[1].units[0]; victim.ability="FAST"; bp[1].ability_track=1
 sim.kill_unit(owner,bp[1],victim)
 assert bp[1].ability_track==0 and victim in bp[1].respawn_zone
 sim.return_from_respawn(bp[1],board,bg.occupied())
 assert victim in bp[1].respawn_ready and victim.position is None
 assert sim.place_respawned_unit(bp[1],victim,board,bg.occupied()) and victim.position is not None
 # If every starting space is occupied, the unit remains in the ready pool.
 blocked=sim.Unit("Green",99,None); bp[1].respawn_ready.append(blocked)
 assert not sim.place_respawned_unit(bp[1],blocked,board,set(board.starting_spaces["blue"]))
 assert blocked in bp[1].respawn_ready and blocked.position is None
 # A respawn consumes its assigned action: place at the selected space, but do
 # do not also execute the card (REST in this regression test).
 victim.position=None
 if victim not in bp[1].respawn_ready: bp[1].respawn_ready.append(victim)
 chosen=sorted(board.starting_spaces[bp[1].color]-bg.occupied())[0]
 energy_before_respawn=bp[1].energy
 bg._execute_action(bp[1],PlannedAction("REST",victim.number,respawn_position=chosen))
 assert victim.position==chosen and victim not in bp[1].respawn_ready
 assert bp[1].energy==energy_before_respawn
 assert bg.events[-1].detail.startswith("Respawn action consumed")
 # Stamina grants one energy for taking a Move action even when blocked.
 stamina=sim.Unit("Blue",99,owner.units[0].position,"STAMINA")
 before=owner.energy
 sim.resolve_move_card(board,owner,stamina,"RUN",[],bg.occupied())
 assert owner.energy==min(32,before+1)
 return {"full_game":result,"bidding_test":"passed","special_tie_test":"passed","respawn_test":"passed","stamina_test":"passed","status":"passed"}

if __name__=="__main__": print(json.dumps(smoke_tests(),indent=2))
