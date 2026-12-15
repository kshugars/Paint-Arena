"""Paint Arena competitive AI v2.4 legal-path and objective-race-aware: autonomous bidding, planning and tournaments.

Uses the v1.7 rules engine and v1.6 tactical evaluation primitives. The three
profiles are heuristic opponents, not trained/optimal agents. All randomness is
seeded through the game RNG for reproducibility.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import asdict
from pathlib import Path
import argparse, importlib.util, json, random, statistics, sys

HERE=Path(__file__).resolve().parent

def load_module(name, filename):
    spec=importlib.util.spec_from_file_location(name, HERE/filename)
    mod=importlib.util.module_from_spec(spec); sys.modules[name]=mod; spec.loader.exec_module(mod)
    return mod

engine=load_module('paint_arena_engine_v19','paint_arena_engine_v19.py')
sim=engine.sim
# Load the policy module after its mechanics dependency is registered.
ai=load_module('paint_arena_ai_v16','paint_arena_ai_v16.py')

PROFILES=ai.PROFILES

# Experimental round timing multipliers. These are deliberately modest and
# affect the AI's estimated utility, not the rules or printed card effects.
# FLAG stays at 1.0: its printed 2 VP does not become intrinsically larger
# late in the game. Ability value declines as fewer rounds remain to exploit it.
ROUND_CARD_MULTIPLIERS = {
    'SHOOT': (0.90,1.00,1.00,1.10,1.00,1.15,1.00,1.15),
    'QUICK_SHOT': (0.90,1.00,1.00,1.10,1.00,1.15,1.00,1.15),
    'MOVE_AND_SHOOT': (1.00,1.05,1.05,1.10,1.05,1.15,1.05,1.15),
    'SHOOT_AND_MOVE': (1.00,1.05,1.05,1.10,1.05,1.15,1.05,1.15),
    'GRENADE': (0.80,0.95,1.00,1.05,1.00,1.10,1.00,1.10),
    'FLAG': (1.00,1.00,1.00,1.00,1.00,1.00,1.00,1.00),
    'THINK': (1.30,1.15,1.05,0.95,0.90,0.80,0.70,0.60),
    'REST': (1.30,1.15,1.05,0.95,0.90,0.80,0.70,0.60),
    'STEP': (1.15,1.10,1.00,1.00,1.00,1.00,0.95,0.90),
    'WALK': (1.25,1.15,1.00,1.00,1.00,0.95,0.90,0.85),
    'RUN': (1.35,1.20,1.00,1.00,1.00,0.95,0.90,0.85),
    'DIVE': (1.35,1.20,1.00,1.00,1.00,0.95,0.90,0.85),
    'ABILITY_ACCURACY': (1.35,1.30,1.20,1.10,1.00,0.90,0.80,0.70),
    'ABILITY_DODGE': (1.35,1.30,1.20,1.10,1.00,0.90,0.80,0.70),
    'ABILITY_FAST': (1.35,1.30,1.20,1.10,1.00,0.90,0.80,0.70),
    'ABILITY_SMART': (1.35,1.30,1.20,1.10,1.00,0.90,0.80,0.70),
    'ABILITY_SNEAKY': (1.35,1.30,1.20,1.10,1.00,0.90,0.80,0.70),
    'ABILITY_STAMINA': (1.35,1.30,1.20,1.10,1.00,0.90,0.80,0.70),
}
def card_round_multiplier(card, round_no):
    # v2.0 isolates planning changes: no experimental timing multipliers.
    return 1.0


# The bidding board's slots are one per player. Slot number controls turn order
# and card count; bid value controls only energy paid and outbidding.
def _slot_card_counts(n): return engine.slot_capacities(n)

def choose_bid_for_player(game, player, profile, current_player_slot=None):
    """Value initiative, card quantity, energy, and the cards actually offered."""
    slots=sorted(game.bid_slots.values(), key=lambda x:x.number)
    n=len(slots); candidates=[]; energy=player.energy
    # First-slot initiative is deliberately valuable: acting before opponents
    # can claim scoring hexes or eliminate a unit is often worth a card.
    early_weights={"Aggressive":2.8,"Strategic":3.8,"Balanced":3.3}
    card_weights={"Aggressive":1.05,"Strategic":0.72,"Balanced":0.9}
    for slot in slots:
        if slot.bidder==player.name: continue
        floor=slot.bid_value if slot.bidder else -1
        legal=[v for v in engine.BID_VALUES if v>floor and v<=energy]
        if not legal: continue
        early=(n-slot.number)/(max(1,n-1))
        cards=slot.capacity
        # A card is useful, but it does not automatically outweigh going first.
        card_utility=card_weights[profile.name]*cards
        initiative=early_weights[profile.name]*early
        # Increase initiative value when active scoring is imminent and board is contested.
        round_no=game.round_index+1
        active=engine.ROUND_SCORING.get(round_no,{})
        contested=sum(1 for u in player.living_units() if u.position is not None)
        urgency=(0.45 if active else 0.15) + min(0.35,contested*0.06)
        initiative*=1.0+urgency
        bid=0 if slot.bidder is None else min(legal)
        energy_cost=bid*(0.12 if profile.name=="Aggressive" else 0.15 if profile.name=="Strategic" else 0.14)
        displacement=0.25 if slot.bidder else 0.0
        utility=card_utility+initiative-energy_cost+displacement
        candidates.append((utility,-bid,-slot.number,slot.number,bid))
    if not candidates: return None
    best=max(candidates)
    return best[3],best[4]

def run_auction(game, profiles, rng):
    game.begin_bidding()
    # Each still-unplaced player bids in first-player order. Outbid players
    # re-enter the queue; a hard cap guards against pathological bidding loops.
    queue=list(game.bidding_order()); turns=0; max_turns=200
    while not game.bidding_complete():
        if turns>=max_turns: raise RuntimeError('Auction did not converge within 200 bids')
        p=queue.pop(0); turns+=1
        if any(s.bidder==p.name for s in game.bid_slots.values()):
            continue
        choice=choose_bid_for_player(game,p,profiles[p.name])
        if choice is None:
            # If no affordable legal bid remains, the auction cannot be completed
            # under this AI's current energy. Fail loudly instead of inventing energy.
            raise RuntimeError(f'{p.name} cannot afford any unclaimed/outbid slot')
        slot,bid=choice
        displaced=game.bid_slots[slot].bidder
        game.place_bid(p.name,slot,bid)
        if displaced:
            displaced_player=game.by_name[displaced]
            # The displaced player must bid again; place them at the back.
            queue.append(displaced_player)
        # Still-unplaced players remain queued; placed players are skipped if popped.
        if not queue and not game.bidding_complete():
            queue=[x for x in game.bidding_order() if not any(s.bidder==x.name for s in game.bid_slots.values())]
    game.finalize_bidding()
    return turns

def _best_targets(game,p,u,card):
    """Rank shots by expected tactical payoff, not hit chance alone."""
    enemies=[]; rate=2 if card in ('QUICK_SHOT','MOVE_AND_SHOOT','SHOOT_AND_MOVE') else 1
    leader_points=max(x.points for x in game.players)
    leaders={x.name for x in game.players if x.points==leader_points}
    for ep in game.players:
        if ep.name==p.name: continue
        for eu in ep.living_units():
            if not ai.legal_shot(game.board,u,eu,game.occupied()): continue
            line=game.board.shooting_line(u.position,eu.position)
            between=max(0,len(line)-2); cover=game.board.behind_cover(line)
            dice=sim.adjusted_shoot_dice(between*rate,accuracy=u.ability=='ACCURACY',dodge=eu.ability=='DODGE' and not cover)
            miss=0.5 if cover else 1/6
            success_per_die=0.5 if cover else 5.0/6.0
            chance=1.0 if dice==0 else success_per_die**dice
            # A successful hit eliminates; value removal of abilities and scoring presence.
            score=chance*(1.0 + (0.65 if eu.ability else 0.0) + (0.85 if ep.name in leaders else 0.0))
            active=engine.ROUND_SCORING.get(game.round_index+1,{})
            if game.board.scoring_colors.get(eu.position) in active:
                score += chance*(0.35+active[game.board.scoring_colors[eu.position]]*0.18)
            # Penalize very unlikely shots unless no better legal use exists.
            score -= (1-chance)*0.45
            enemies.append((score,ep,eu))
    enemies.sort(key=lambda x:(x[0], ai._player_frame_key(game.board,p,x[2].position),
                               -x[2].number, x[1].color),reverse=True)
    return enemies

def _cached_grenade_target_effect(board, token, target):
    """Return exact (dice, wall_blocked, behind_cover) geometry for one ray.

    Candidate scoring revisits the same token/target pairs many times. Cache
    the combined result so repeated evaluations avoid rebuilding geometry
    signatures, wall-ray checks, hex lines, and cover scans. Board edits to
    cells, walls, or barrels invalidate the cache before the next lookup.
    """
    geometry = (frozenset(board.walls), frozenset(board.cells),
                frozenset(board.barrels))
    if getattr(board, "_pa_grenade_effect_geometry", None) != geometry:
        board._pa_grenade_effect_geometry = geometry
        board._pa_grenade_effect_cache = {}
    cache = board._pa_grenade_effect_cache
    key = (token, target)
    effect = cache.get(key)
    if effect is None:
        dice = sim.grenade_dice_for_target(token, target)
        if dice is None:
            effect = (None, False, False)
        elif board.grenade_wall_blocks(token, target):
            effect = (dice, True, False)
        else:
            # behind_cover(hex_line(token, target)) delegates to cover_between
            # using only the line endpoints, so this is exactly equivalent.
            effect = (dice, False,
                      board.cover_between(token, target) is not None)
        cache[key] = effect
    return effect


def _best_grenade_token(game,p,u,profile):
    board = game.board
    geometry = (frozenset(board.walls), frozenset(board.cells),
                frozenset(board.barrels),
                tuple(sorted((color, frozenset(spaces))
                             for color, spaces in board.starting_spaces.items())))
    if getattr(board, "_pa_best_grenade_geometry", None) != geometry:
        board._pa_best_grenade_geometry = geometry
        board._pa_best_grenade_cache = {}
    state = tuple(
        (owner.name, tuple((unit.number, unit.position, unit.ability, unit.alive)
                           for unit in owner.units))
        for owner in game.players
    )
    cache_key = (p.name, p.color, u.number, u.position,
                 profile.combat_weight, state)
    best_cache = board._pa_best_grenade_cache
    if cache_key in best_cache:
        return best_cache[cache_key]

    best=None
    for token in board.cells:
        if sim.hex_distance(u.position,token)>4: continue
        score=0.0
        for owner in game.players:
            for victim in owner.living_units():
                if victim.position is None: continue
                dice, blocked, cover = _cached_grenade_target_effect(
                    board, token, victim.position)
                if dice is None or blocked: continue
                success_per_die=0.5 if cover else 5.0/6.0
                chance=success_per_die**dice
                if owner.name != p.name:
                    weight = 1.0 + (0.2 if victim.ability else 0.0)
                else:
                    # Easy AI must strongly avoid friendly fire, especially a
                    # grenade that hits the throwing unit at its own position.
                    weight = -5.0 if victim is u else -2.25
                score += weight * chance
        score *= profile.combat_weight
        key=(score, ai._player_frame_key(board,p,token))
        if best is None or key>best[0]: best=(key,token)
    # Do not use a grenade unless its expected enemy value exceeds all
    # expected friendly damage. This prevents "best of bad options" throws.
    result=(best[0][0],best[1]) if best and best[0][0] > 0.0 else None
    best_cache[cache_key] = result
    return result

def _movement_path(game,p,u,card,profile):
    if u.position is None: return []
    active=set(engine.ROUND_SCORING[game.round_index+1])
    occupied=game.occupied()-{u.position}
    steps={'WALK':2 if u.ability=='FAST' else 1,'RUN':2,'DIVE':3,'STEP':1,'MOVE_AND_SHOOT':1,'SHOOT_AND_MOVE':1}[card]
    if card=='DIVE':
        return ai.choose_dive_path(game.board,p,game.players,u,occupied,active,profile)
    return ai.choose_move(game.board,p,game.players,u,occupied,steps,active,profile)

def _score_candidate(game,p,u,card,profile, audit=None):
    # A respawn-ready unit must spend its next assigned action returning.
    if u in p.respawn_ready: return 100.0
    if not u.alive or u.position is None: return -1e6
    active=set(engine.ROUND_SCORING[game.round_index+1]); occ=game.occupied()
    base=ai.card_value(card,p,game.players,game.board,u,active,occ,profile)
    if card in ('SHOOT','QUICK_SHOT','MOVE_AND_SHOOT','SHOOT_AND_MOVE'):
        targets=_best_targets(game,p,u,card)
        if not targets: return -1.25
        base+=targets[0][0]*profile.combat_weight*1.55
        if targets[0][0] < 0.35: base -= 0.9
        if card=='QUICK_SHOT': base+=sum(x[0] for x in targets[1:2])*profile.combat_weight*1.2
    elif card=='GRENADE':
        g=_best_grenade_token(game,p,u,profile)
        if not g: return -0.8
        base+=g[0]*2.5
    elif card=='FLAG': base+=profile.scoring_weight*1.0
    elif card in ('REST','THINK'):
        # Energy track has hard cap and its position contributes only as tie-breaker.
        base+=profile.energy_weight*max(0, min(32-p.energy, 5 if card=='THINK' else 3))*0.12
    elif card.startswith('ABILITY_'):
        if u.ability is not None: return -1.0
        # Ability is durable across rounds and improves track tiebreak value.
        base+=0.8
    round_no=game.round_index+1
    multiplier=card_round_multiplier(card,round_no)
    adjusted=base*multiplier
    if audit is not None:
        audit.append({'round':round_no,'player':p.name,'profile':profile.name,
          'unit':u.number,'card':card,'base_utility':round(base,5),
          'round_multiplier':multiplier,'adjusted_utility':round(adjusted,5),
          'selected':False})
    return adjusted

def _plan_synergy(actions, game, player):
    """Small, explicit bonuses for coherent action combinations on one unit."""
    movement={'STEP','WALK','RUN','DIVE'}
    shooting={'SHOOT','QUICK_SHOT'}
    by_unit={}
    for i,(card,unit_no) in enumerate(actions):
        by_unit.setdefault(unit_no,[]).append((i,card))
    bonus=0.0
    details=[]
    for unit_no,items in by_unit.items():
        if len(items)<2: continue
        ordered=sorted(items)
        cards=[x[1] for x in ordered]
        if any(c in movement for c in cards) and any(c in shooting for c in cards):
            # The order matters: movement followed by a shot can improve range/position.
            move_i=min(i for i,c in ordered if c in movement)
            shot_i=min(i for i,c in ordered if c in shooting)
            if move_i < shot_i:
                bonus += 0.55
                details.append({'unit':unit_no,'type':'move_then_shoot','bonus':0.55})
        ability_i=next((i for i,c in ordered if c.startswith('ABILITY_')),None)
        if ability_i is not None and any(i>ability_i and not c.startswith('ABILITY_') for i,c in ordered):
            bonus += 0.25
            details.append({'unit':unit_no,'type':'ability_before_action','bonus':0.25})
        if sum(c in movement for c in cards)>=2:
            bonus += 0.10
            details.append({'unit':unit_no,'type':'movement_sequence','bonus':0.10})
    return bonus,details


def make_competitive_plan(game,p,profile):
    """Beam-search complete legal plans instead of greedily committing one action at a time.

    Candidate utilities are evaluated against the current board state, as in v1.9.
    The search globally optimizes card-to-unit assignments under card availability
    and the two-actions-per-unit limit, with modest, logged sequence-combination bonuses.
    """
    available=list(sim.PLAYER_ACTION_DECK.elements())+list(game.bid_cards[p.name])
    available=sorted(available)
    audit=getattr(game,'card_value_log',None)
    # Cache the unchanged-state tactical score for every card/unit pair.
    scores={}
    for card in sorted(set(available)):
        for u in p.units:
            scores[(card,u.number)]=_score_candidate(game,p,u,card,profile,audit)

    # State: (utility, ordered assignments, per-unit action counts, remaining cards).
    # Beam search is deterministic; tie-breaking uses card/unit names, not randomness.
    beam=[(0.0,tuple(),tuple(0 for _ in p.units),tuple(available),0.0)]
    beam_width=80
    movement={'STEP','WALK','RUN','DIVE'}
    shooting={'SHOOT','QUICK_SHOT'}
    for depth in range(game.action_count):
        expanded=[]
        for total,actions,counts,remaining,synergy_so_far in beam:
            for card in sorted(set(remaining)):
                for idx,u in enumerate(p.units):
                    if counts[idx]>=2: continue
                    value=scores[(card,u.number)]
                    prior=[c for c,unit_no in actions if unit_no==u.number]
                    delta=0.0
                    if prior:
                        if (not card.startswith('ABILITY_')) and any(c.startswith('ABILITY_') for c in prior):
                            delta += 0.25
                        if card in movement and any(c in movement for c in prior):
                            delta += 0.10
                        if card in shooting and any(c in movement for c in prior):
                            delta += 0.55
                    new_actions=actions+((card,u.number),)
                    new_counts=list(counts); new_counts[idx]+=1
                    new_remaining=list(remaining); new_remaining.remove(card)
                    objective=total+value+delta
                    expanded.append((objective,new_actions,tuple(new_counts),tuple(new_remaining),synergy_so_far+delta))
        if not expanded:
            raise RuntimeError(f'Beam search found no legal continuation for {p.name} at action {depth+1}')
        expanded.sort(key=lambda x:(x[0],tuple((c,-u) for c,u in x[1])),reverse=True)
        beam=expanded[:beam_width]

    best=beam[0]
    actions=best[1]
    synergy,synergy_details=_plan_synergy(actions,game,p)
    planned=[engine.PlannedAction(card,unit_no) for card,unit_no in actions]
    if len(planned)!=game.action_count:
        raise RuntimeError(f'Could only assign {len(planned)} of {game.action_count} required actions for {p.name}')

    # Record the chosen assignment and close alternatives for later diagnosis.
    selected=set(actions)
    if audit is not None:
        for row in audit:
            if row['round']==game.round_index+1 and row['player']==p.name:
                row['selected']=((row['card'],row['unit']) in selected)
    diagnostics=getattr(game,'plan_diagnostic_log',None)
    if diagnostics is not None:
        diagnostics.append({
            'round':game.round_index+1,'player':p.name,'profile':profile.name,
            'planner':'beam_search','beam_width':beam_width,
            'plan_utility':round(best[0],5),'base_utility':round(sum(scores[x] for x in actions),5),
            'synergy_bonus':round(synergy,5),'synergy_details':synergy_details,
            'actions':[{'card':c,'unit':u,'candidate_utility':round(scores[(c,u)],5)} for c,u in actions],
            'top_alternative_plan_utility':round(beam[1][0],5) if len(beam)>1 else None,
            'gap_to_alternative':round(best[0]-beam[1][0],5) if len(beam)>1 else None
        })
    return planned

def play_game(colors=('red','blue','yellow','green'), profile_names=None, seed=1):
    layout=sim.load_keep_layout_json(str(HERE/'keep_board_setup_v14.json'))
    board=sim.HexBoard(cells=layout.cells,walls=layout.walls,barrels=layout.barrels,scoring_colors=layout.scoring_colors,starting_spaces=layout.starting_spaces)
    players=engine.make_players(board,list(colors))
    names=profile_names or ['balanced']*len(players)
    if len(names)!=len(players): raise ValueError('Need one AI profile per player')
    profiles={p.name:PROFILES[n.lower()] for p,n in zip(players,names)}
    rng=random.Random(seed); game=engine.PaintArenaGame(board,players,rng=rng)
    game.ai_profiles=profiles
    game.card_value_log=[]
    game.plan_diagnostic_log=[]
    auction_turns=0
    for _ in range(8):
        auction_turns+=run_auction(game,profiles,rng)
        for p in players:
            p._ai_round=game.round_index+1
            game.plan(p.name,make_competitive_plan(game,p,profiles[p.name]))
        game.start_execution(); game.execute_round_actions(); game.score_and_cleanup()
    ranked=game.standings(); winner=game.winner()
    return {'seed':seed,'profiles':{p.name:profiles[p.name].name for p in players},'winner':winner.name if winner else 'TIE',
      'rounds':game.round_index,'auction_turns':auction_turns,'events':len(game.events),'card_value_log':game.card_value_log,'plan_diagnostic_log':game.plan_diagnostic_log,
      'standings':[{'player':p.name,'profile':profiles[p.name].name,'points':p.points,'energy':p.energy,'kill':p.kill_track,'respawn':p.respawn_track,'ability':p.ability_track,'track_tiebreak':p.energy+p.kill_track+p.respawn_track+p.ability_track} for p in ranked]}

def run_tournament(games=100, colors=('red','blue','yellow','green'), matchup=('aggressive','strategic','balanced','balanced'), seed=20261201):
    if len(matchup)!=len(colors): raise ValueError('Matchup length must equal player count')
    results=[]
    for i in range(games):
        shift=i % len(matchup)
        seated=tuple(matchup[shift:]+matchup[:shift])
        results.append(play_game(colors,seated,seed+i))
    wins=Counter(r['winner'] for r in results)
    by_profile=Counter()
    points=Counter(); played=Counter()
    for r in results:
        for row in r['standings']:
            by_profile[(row['profile'],r['winner']==row['player'])]+=1
            points[row['profile'].lower()]+=row['points']; played[row['profile'].lower()]+=1
    summary={'games':games,'players':len(colors),'matchup':list(matchup),'wins_by_player':dict(wins),
      'win_rate_by_profile':{p:round(sum(1 for r in results for row in r['standings'] if row['profile'].lower()==p and r['winner']==row['player'])/max(1,sum(1 for r in results for row in r['standings'] if row['profile'].lower()==p)),3) for p in set(matchup)},
      'average_points_by_profile':{p:round(points[p]/played[p],2) for p in set(matchup)},
      'average_game_points':round(statistics.mean(sum(x['points'] for x in r['standings']) for r in results),2)}
    return {'summary':summary,'games':results}

def self_test():
    # A representative 4-player game and a compact 2-player game.
    a=play_game(('green','blue'),('aggressive','strategic'),seed=118)
    b=play_game(('red','blue','yellow','green'),('aggressive','strategic','balanced','balanced'),seed=119)
    assert a['rounds']==8 and b['rounds']==8
    assert all(len(x['standings']) in (2,4) for x in (a,b))
    return {'status':'passed','two_player':a,'four_player':b}

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--games',type=int,default=0); parser.add_argument('--seed',type=int,default=20261201); parser.add_argument('--players',type=int,choices=(2,4),default=4)
    args=parser.parse_args()
    colors={2:('blue','yellow'),4:('red','blue','yellow','green')}[args.players]
    if args.games: print(json.dumps(run_tournament(args.games,colors,tuple(['aggressive','strategic','balanced','balanced','strategic','aggressive'][:args.players]),args.seed),indent=2))
    else: print(json.dumps(self_test(),indent=2))

# --- v2.1: shallow stateful planning experiment --------------------------------
# This planner updates the acting player's hypothetical positions, abilities,
# and energy after each planned action. It deliberately does not predict random
# combat outcomes or opponents' intervening actions.

def _shot_utility_now(game, p, u, card, profile):
    targets = _best_targets(game, p, u, card)
    if not targets:
        return -1.25
    value = targets[0][0] * profile.combat_weight * 1.55
    if targets[0][0] < 0.35:
        value -= 0.9
    if card == 'QUICK_SHOT':
        value += sum(x[0] for x in targets[1:2]) * profile.combat_weight * 1.2
    return value



def _reachable_enemy_positions(board, start, occupied, max_steps, cache=None):
    """Return legal reachable cells and shortest paths, respecting walls/barrels/units."""
    blocked=set(occupied)-{start}
    cache_key=(start,tuple(sorted(blocked)),max_steps)
    if cache is not None and cache_key in cache:
        return cache[cache_key]
    # Expand only through the requested movement depth. The per-game cache is
    # shared by all hypothetical planner branches, so identical opponent
    # reachability queries are computed once rather than once per candidate.
    frontier=[(start,())]
    seen={start}
    found=[(start,())]
    head=0
    while head < len(frontier):
        pos,path=frontier[head]
        head+=1
        if len(path)>=max_steps:
            continue
        for nxt in sim.neighbors(pos):
            if nxt in seen or not board.can_step(pos,nxt,blocked):
                continue
            seen.add(nxt)
            np=path+(nxt,)
            found.append((nxt,np)); frontier.append((nxt,np))
    if cache is not None:
        cache[cache_key]=found
    return found


def _opponent_response_risk(game, player, target_unit, profile, depth):
    """Estimate direct and movement-enabled enemy shot exposure before response.

    Opponent movement is bounded to one move action followed by a shot when the
    known hand contains both card types, or a combined MOVE_AND_SHOOT card.
    Candidate paths obey the actual board's step, wall, barrel, and occupancy rules.
    This predicts opportunity, not opponent certainty or dice outcomes.
    """
    if target_unit.position is None or not target_unit.alive:
        return 0.0, []
    my_slot=game._slot_for(player.name)
    round_no=game.round_index+1
    active=engine.ROUND_SCORING.get(round_no,{})
    occupied=game.occupied()
    reach_cache=getattr(game,'_v23_reach_cache',None)
    if reach_cache is None:
        reach_cache={}; game._v23_reach_cache=reach_cache
    total_risk=0.0
    sources=[]
    leader_points=max(x.points for x in game.players)
    leaders={x.name for x in game.players if x.points==leader_points}
    for enemy_owner in game.players:
        if enemy_owner.name==player.name:
            continue
        enemy_slot=game._slot_for(enemy_owner.name)
        can_respond=(enemy_slot>my_slot) or (depth<game.action_count-1)
        if not can_respond:
            continue
        hand=list(sim.PLAYER_ACTION_DECK.elements())+list(game.bid_cards[enemy_owner.name])
        shot_cards=sum(1 for c in hand if c in ('SHOOT','QUICK_SHOT'))
        combined_cards=sum(1 for c in hand if c=='MOVE_AND_SHOOT')
        move_cards=sum(1 for c in hand if c in ('STEP','WALK','RUN','DIVE'))
        if not (shot_cards or combined_cards):
            continue
        enemy_profile=getattr(game,'ai_profiles',{}).get(enemy_owner.name)
        aggression=getattr(enemy_profile,'aggression',0.5)
        combat_weight=getattr(enemy_profile,'combat_weight',1.0)
        for shooter in enemy_owner.living_units():
            if shooter.position is None:
                continue
            # Candidate firing origins: current cell plus endpoints reachable
            # with each movement card actually present in the opponent's hand.
            # Respect the distinct card rules: RUN=2, WALK=1 (FAST=2),
            # STEP=1, DIVE=up to 3 in a straight line, combined=1.
            origins=[(shooter.position,(),False,None)]
            movement_specs=[]
            for move_card in ('STEP','WALK','RUN','DIVE','MOVE_AND_SHOOT'):
                if move_card not in hand:
                    continue
                if move_card=='MOVE_AND_SHOOT' and not combined_cards:
                    continue
                if move_card!='MOVE_AND_SHOOT' and not (shot_cards and move_cards):
                    continue
                movement_specs.append(move_card)
            for move_card in movement_specs:
                for pos,path in _reachable_for_move_card(game.board,shooter.position,occupied,
                        move_card,fast=shooter.ability=='FAST',cache=reach_cache):
                    if path:
                        origins.append((pos,path,True,move_card))
            best=None
            # These values are invariant across every candidate firing origin
            # for this shooter/target pair; compute them once, not per origin.
            shot_occupied=occupied-{target_unit.position,shooter.position}
            rates=[2] if any(c=='QUICK_SHOT' for c in hand) else [1]
            if any(c=='SHOOT' for c in hand): rates.append(1)
            if combined_cards: rates.append(1)
            for origin,path,moved,move_card in [(x[0],x[1],x[2],None) if len(x)==3 else x for x in origins]:
                line=game.board.shooting_line(origin,target_unit.position)
                if line is None or game.board.shot_blocked_by_wall_or_unit(line,shot_occupied):
                    continue
                cover=game.board.behind_cover(line)
                if target_unit.ability=='SNEAKY' and cover:
                    continue
                between=max(0,len(line)-2)
                # Use one-die shot for SHOOT and two-die shot for QUICK_SHOT.
                best_hit=0.0; best_dice=0; best_rate=1
                for rate in rates:
                    dice=sim.adjusted_shoot_dice(between*rate,accuracy=shooter.ability=='ACCURACY',dodge=target_unit.ability=='DODGE' and not cover)
                    miss=0.5 if cover else (1.0/6.0)
                    success_per_die=0.5 if cover else 5.0/6.0
                    chance=1.0 if dice==0 else success_per_die**dice
                    if chance>best_hit:
                        best_hit,best_dice,best_rate=chance,dice,rate
                if best is None or best_hit>best['hit']:
                    best={'origin':origin,'path':path,'moved':moved,'move_card':move_card,'hit':best_hit,'dice':best_dice,'cover':cover,'rate':best_rate}
            if best is None:
                continue
            # Probability of spending a response action on the shot. Movement
            # opportunities require a matching move card as well as a shot card.
            if best['moved']:
                if best.get('move_card')=='MOVE_AND_SHOOT':
                    action_prob=min(0.46,0.18+0.10*combined_cards)
                elif shot_cards and move_cards:
                    action_prob=min(0.40,0.08+0.045*shot_cards+0.035*move_cards)
                else:
                    continue
            else:
                action_prob=min(0.62,0.12+0.10*shot_cards+0.08*combined_cards)
            color=game.board.scoring_colors.get(target_unit.position)
            score_value=active.get(color,0)
            target_priority=(1.0+(0.65 if target_unit.ability else 0.0)
                +(0.85 if target_unit.owner in leaders else 0.0)
                +(0.35+score_value*0.18 if score_value else 0.0))
            consequence=1.0+(0.45 if target_unit.ability else 0.0)+score_value*0.28
            contribution=(best['hit']*consequence*action_prob
                *(0.65+0.55*aggression)*max(0.55,combat_weight))
            total_risk+=contribution
            sources.append({'opponent':enemy_owner.name,'shooter':shooter.number,
                'predicted_origin':best['origin'],'predicted_path':list(best['path']),
                'movement_enabled':best['moved'],'movement_card':best.get('move_card'),'hit_probability':round(best['hit'],4),
                'response_action_probability':round(action_prob,4),'target_priority':round(target_priority,4),
                'risk':round(contribution,4),'cover':best['cover'],'dice':best['dice'],
                'opponent_slot':enemy_slot})
    return total_risk,sources


def _legal_path_distances(board, start, occupied, targets=None):
    """Shortest legal distances to requested targets, stopping once all are found.

    The previous implementation traversed the entire connected board even
    though objective-race evaluation only reads scoring-space distances.
    Every returned target distance is still the exact BFS shortest distance.
    """
    if start is None:
        return {}
    target_set=set(board.scoring_colors) if targets is None else set(targets)
    if not target_set:
        return {}
    blocked=set(occupied)-{start}
    distances={start:0}
    remaining=target_set-{start}
    if not remaining:
        return {start:0}
    queue=[start]
    head=0
    while head < len(queue) and remaining:
        pos=queue[head]; head+=1
        next_distance=distances[pos]+1
        for nxt in sim.neighbors(pos):
            if nxt in distances or not board.can_step(pos,nxt,blocked):
                continue
            distances[nxt]=next_distance
            queue.append(nxt)
            remaining.discard(nxt)
    return {h:distances[h] for h in target_set if h in distances}

# Preserve the original implementation as a reference for regression tests.
_PA_ORIGINAL_LEGAL_PATH_DISTANCES = _legal_path_distances


def _pa_indexed_legal_path_distances(board, start, occupied, targets=None):
    """Exact shortest legal paths using compact indexed BFS state.

    Board topology (cells, barrels, walls) is compiled into integer adjacency
    once per geometry. Dynamic unit occupancy is still applied on every search.
    This changes only the BFS representation, not reachability or tie handling.
    """
    if start is None:
        return {}
    target_set = set(board.scoring_colors) if targets is None else set(targets)
    if not target_set:
        return {}
    if not (target_set - {start}):
        return {start: 0}

    geometry_key = (frozenset(board.cells), frozenset(board.barrels), frozenset(board.walls))
    compiled = getattr(board, "_pa_path_index_cache", None)
    if compiled is None or compiled[0] != geometry_key:
        cells = tuple(sorted(board.cells))
        index = {cell: i for i, cell in enumerate(cells)}
        adjacency = tuple(
            tuple(index[nxt] for nxt in sim.neighbors(cell)
                  if nxt in index and nxt not in board.barrels
                  and sim.edge_key(cell, nxt) not in board.walls)
            for cell in cells
        )
        compiled = (geometry_key, cells, index, adjacency)
        board._pa_path_index_cache = compiled

    _, cells, index, adjacency = compiled
    start_index = index.get(start)
    if start_index is None:
        return {}
    blocked_indices = {index[cell] for cell in (set(occupied) - {start}) if cell in index}
    target_indices = {index[cell] for cell in target_set if cell in index}
    if not target_indices:
        return {}

    # The supported Paint Arena boards are smaller than 255 cells, so one byte
    # per distance is sufficient. Fall back safely for any larger custom board.
    if len(cells) >= 255:
        return _PA_ORIGINAL_LEGAL_PATH_DISTANCES(board, start, occupied, target_set)
    distances = bytearray([255]) * len(cells)
    distances[start_index] = 0
    queue = [start_index]
    head = 0
    remaining = target_indices - {start_index}
    while head < len(queue) and remaining:
        current = queue[head]
        head += 1
        next_distance = distances[current] + 1
        for nxt in adjacency[current]:
            if nxt in blocked_indices or distances[nxt] != 255:
                continue
            distances[nxt] = next_distance
            queue.append(nxt)
            remaining.discard(nxt)
    return {cells[i]: distances[i] for i in target_indices if distances[i] != 255}


# Keep the function name used by the existing cache wrapper and evaluator.
_legal_path_distances = _pa_indexed_legal_path_distances

def _cached_legal_path_distances(game, start, occupied, targets=None):
    cache=getattr(game,'_v24_path_cache',None)
    if cache is None:
        cache={}; game._v24_path_cache=cache
    target_set=set(game.board.scoring_colors) if targets is None else set(targets)
    key=(start,tuple(sorted(set(occupied)-{start})),tuple(sorted(target_set)))
    if key not in cache:
        cache[key]=_legal_path_distances(game.board,start,set(occupied),target_set)
    return cache[key]


def _objective_race_value(game, player, unit, position):
    """Score access to upcoming scoring cells using legal shortest paths.

    Unlike the v2.3 geometric lower bound, these distances account for walls,
    barrels, board edges, and occupied spaces. An occupied scoring cell is not
    treated as reachable until it becomes vacant.
    """
    if position is None:
        return 0.0, []
    round_no=game.round_index+1
    scoring_values={2:{'green':2,'blue':2,'red':3},3:{'blue':3},4:{'green':3},5:{'red':3},6:{'blue':4,'red':5},7:{'green':4,'blue':5},8:{'green':4,'red':5}}
    active_rounds=[r for r in range(round_no, min(9,round_no+3)) if scoring_values.get(r)]
    all_occupied=game.occupied()
    all_targets={h for h,c in game.board.scoring_colors.items()
                 if any(c in scoring_values[r] for r in active_rounds)}
    occupied=all_occupied-{position}
    our_distances=_cached_legal_path_distances(game,position,occupied,all_targets)
    enemy_maps=[]
    for owner in game.players:
        if owner.name==player.name: continue
        for enemy in owner.living_units():
            if enemy.position is None: continue
            enemy_occ=all_occupied-{enemy.position}
            enemy_maps.append((owner.name,enemy.number,_cached_legal_path_distances(game,enemy.position,enemy_occ,all_targets)))
    details=[]; total=0.0
    for rr in active_rounds:
        colors=scoring_values[rr]
        weight=1.0 if rr==round_no else (0.42/(rr-round_no))
        targets={h for h,c in game.board.scoring_colors.items() if c in colors}
        if not targets:
            continue
        our_options=[(our_distances[h],h) for h in targets if h in our_distances]
        if not our_options:
            continue
        our_dist,our_target=min(our_options)
        enemy_dist=99; enemy_name=None; enemy_unit=None; enemy_target=None
        for owner_name,enemy_number,enemy_distances in enemy_maps:
            options=[(enemy_distances[h],h) for h in targets if h in enemy_distances]
            if options:
                d,h=min(options)
                if d<enemy_dist:
                    enemy_dist,enemy_name,enemy_unit,enemy_target=d,owner_name,enemy_number,h
        # Keep the influence deliberately modest; this is a heuristic estimate,
        # not a promise that the unit can spend enough future actions to arrive.
        margin=enemy_dist-our_dist if enemy_dist<99 else 4
        value=max(-0.65,min(0.65,margin*0.16))*weight
        if our_dist==0:
            value+=0.22*weight
        total+=value
        details.append({'round':rr,'our_distance':our_dist,'our_target':our_target,
            'nearest_opponent':enemy_name,'nearest_opponent_unit':enemy_unit,
            'opponent_distance':enemy_dist if enemy_dist<99 else None,
            'opponent_target':enemy_target,'legal_path':True,'adjustment':round(value,4)})
    return total,details


def _reachable_for_move_card(board, start, occupied, card, fast=False, cache=None):
    """Return legal endpoints for one specific movement card and its real rules."""
    if start is None:
        return []
    if card=='DIVE':
        cache_key=(start,tuple(sorted(set(occupied)-{start})),'DIVE',fast)
        if cache is not None and cache_key in cache:
            return cache[cache_key]
        found=[]
        for direction in sim.HEX_DIRECTIONS:
            path=[]; current=start
            for _ in range(3):
                nxt=sim.hex_add(current,direction)
                if not board.can_step(current,nxt,set(occupied)-{start}):
                    break
                path.append(nxt); current=nxt
                found.append((current,tuple(path)))
        if cache is not None:
            cache[cache_key]=found
        return found
    steps={'STEP':1,'WALK':2 if fast else 1,'RUN':2,'MOVE_AND_SHOOT':1}.get(card,0)
    if not steps:
        return []
    return [(pos,tuple(path)) for pos,path in _reachable_enemy_positions(board,start,set(occupied),steps,cache=cache)]

# Static board-geometry acceleration. Board cells, barrels, and walls are fixed
# for a game, so precomputing legal neighbor edges is exactly equivalent to
# repeated can_step geometry checks; occupancy remains checked dynamically.
# Hex coordinate primitives are pure and operate over a small finite board.
# Memoizing them avoids repeatedly rebuilding the same neighbor coordinates and
# recalculating identical hex distances during search.
from functools import lru_cache
_PA_ORIGINAL_HEX_DISTANCE = sim.hex_distance
_PA_ORIGINAL_NEIGHBORS = sim.neighbors
sim.hex_distance = lru_cache(maxsize=None)(_PA_ORIGINAL_HEX_DISTANCE)
_PA_NEIGHBOR_CACHE = {}
def _pa_cached_neighbors(cell):
    cached=_PA_NEIGHBOR_CACHE.get(cell)
    if cached is None:
        cached=tuple(_PA_ORIGINAL_NEIGHBORS(cell))
        _PA_NEIGHBOR_CACHE[cell]=cached
    return list(cached)
sim.neighbors = _pa_cached_neighbors

_PA_ORIGINAL_CAN_STEP = engine.sim.HexBoard.can_step
_PA_ORIGINAL_SHOOTING_LINE = engine.sim.HexBoard.shooting_line

def _pa_fast_can_step(board, a, b, occupied):
    adjacency=getattr(board,'_pa_static_legal_adjacency',None)
    if adjacency is None:
        sources=set(board.cells)
        for cell in tuple(board.cells):
            sources.update(sim.neighbors(cell))
        adjacency={}
        for source in sources:
            legal=set()
            for dest in sim.neighbors(source):
                if (dest in board.cells and dest not in board.barrels
                        and sim.edge_key(source,dest) not in board.walls):
                    legal.add(dest)
            adjacency[source]=frozenset(legal)
        board._pa_static_legal_adjacency=adjacency
    return b not in occupied and b in adjacency.get(a,())

def _pa_cached_shooting_line(board, shooter, target):
    cache=getattr(board,'_pa_shooting_line_cache',None)
    if cache is None:
        cache={}; board._pa_shooting_line_cache=cache
    key=(shooter,target)
    if key not in cache:
        line=_PA_ORIGINAL_SHOOTING_LINE(board,shooter,target)
        cache[key]=None if line is None else tuple(line)
    line=cache[key]
    return None if line is None else list(line)

engine.sim.HexBoard.can_step = _pa_fast_can_step
engine.sim.HexBoard.shooting_line = _pa_cached_shooting_line

# v2.8 performance-only memoization layer. Cache complete deterministic
# evaluator results for repeated hypothetical states; never quantize inputs.
def _pa_state_signature(game, include_points=False):
    rows=[]
    for owner in game.players:
        units=tuple((u.number,u.position,u.ability,u.alive) for u in owner.units)
        rows.append((owner.name, units, owner.points if include_points else None))
    return tuple(rows)

_PA_ORIGINAL_OPPONENT_RESPONSE_RISK = _opponent_response_risk
_PA_ORIGINAL_OBJECTIVE_RACE_VALUE = _objective_race_value

def _pa_cached_opponent_response_risk(game, player, target_unit, profile, depth):
    cache=getattr(game,'_pa_opponent_risk_eval_cache',None)
    if cache is None:
        cache={}; game._pa_opponent_risk_eval_cache=cache
    slots=tuple((s.number,s.bidder,s.bid_value) for s in sorted(game.bid_slots.values(),key=lambda x:x.number))
    hands=tuple((name,tuple(sorted(cards))) for name,cards in sorted(game.bid_cards.items()))
    profiles=getattr(game,'ai_profiles',{})
    profile_sig=tuple((name,getattr(pr,'name',None),getattr(pr,'aggression',None),
                       getattr(pr,'combat_weight',None)) for name,pr in sorted(profiles.items()))
    key=(player.name,target_unit.owner,target_unit.number,target_unit.position,
         target_unit.ability,target_unit.alive,getattr(profile,'name',None),
         getattr(profile,'aggression',None),getattr(profile,'combat_weight',None),
         depth,game.round_index,game.action_count,_pa_state_signature(game,True),
         slots,hands,profile_sig)
    if key not in cache:
        cache[key]=_PA_ORIGINAL_OPPONENT_RESPONSE_RISK(game,player,target_unit,profile,depth)
    return cache[key]

def _pa_cached_objective_race_value(game, player, unit, position):
    cache=getattr(game,'_pa_objective_race_eval_cache',None)
    if cache is None:
        cache={}; game._pa_objective_race_eval_cache=cache
    key=(player.name,unit.owner,unit.number,position,game.round_index,
         _pa_state_signature(game,False))
    if key not in cache:
        cache[key]=_PA_ORIGINAL_OBJECTIVE_RACE_VALUE(game,player,unit,position)
    return cache[key]

# Preserve the exact evaluator implementations; only memoize their pure outputs.
_opponent_response_risk = _pa_cached_opponent_response_risk
_objective_race_value = _pa_cached_objective_race_value


def _stateful_candidate(game, p, u, card, profile, positions, abilities, energy, respawn_pending, depth):
    """Evaluate one action in a hypothetical state and return its successor state."""
    # Install this branch's own-unit state temporarily. Other players remain at
    # the real planning snapshot; no live game state is retained after the call.
    for unit in p.units:
        unit.position = positions[unit.number - 1]
        unit.ability = abilities[unit.number - 1]
    old_energy = p.energy
    p.energy = energy
    try:
        if respawn_pending[u.number - 1]:
            starts = sorted(game.board.starting_spaces.get(p.color, set()),
                            key=lambda pos: ai._player_frame_key(game.board, p, pos))
            occupied = game.occupied()
            dest = next((x for x in starts if x not in occupied), None)
            new_positions = list(positions)
            new_pending = list(respawn_pending)
            if dest is not None:
                new_positions[u.number - 1] = dest
                new_pending[u.number - 1] = False
            return 4.0, tuple(new_positions), abilities, energy, tuple(new_pending), {'kind':'respawn','placed':dest is not None}

        if not u.alive or u.position is None:
            return -1e6, positions, abilities, energy, respawn_pending, {'kind':'unavailable'}

        movement_cards = {'STEP','WALK','RUN','DIVE'}
        combined = {'MOVE_AND_SHOOT','SHOOT_AND_MOVE'}
        new_positions = list(positions)
        new_abilities = list(abilities)
        new_energy = energy
        detail = {'kind':'ordinary'}

        if card in movement_cards or card in combined:
            start = u.position
            before = ai._position_value(profile, game.board, p, game.players, start,
                                        set(engine.ROUND_SCORING[game.round_index+1]), p.energy)
            shot_before = _shot_utility_now(game,p,u,card,profile) if card in combined and card=='SHOOT_AND_MOVE' else 0.0
            path = _movement_path(game,p,u,card,profile)
            dest = path[-1] if path else start
            if card == 'MOVE_AND_SHOOT':
                u.position = dest
                shot_after = _shot_utility_now(game,p,u,card,profile)
                shot_value = shot_after
            elif card == 'SHOOT_AND_MOVE':
                shot_value = shot_before
            else:
                shot_value = 0.0
            # Evaluate destination using the actual hypothetical occupancy.
            u.position = dest
            after = ai._position_value(profile, game.board, p, game.players, dest,
                                       set(engine.ROUND_SCORING[game.round_index+1]), p.energy)
            # Use the source position for the baseline risk, then destination.
            u.position = start
            start_risk, _ = _opponent_response_risk(game,p,u,profile,depth)
            u.position = dest
            end_risk, risk_sources = _opponent_response_risk(game,p,u,profile,depth)
            risk_delta = end_risk - start_risk
            race_before, race_before_detail = _objective_race_value(game,p,u,start)
            race_after, race_after_detail = _objective_race_value(game,p,u,dest)
            race_delta = race_after - race_before
            value = after - before + shot_value - risk_delta + race_delta
            if card == 'STEP':
                value += 0.25
                new_energy = min(32, new_energy + 1 + (1 if u.ability == 'SMART' else 0))
            if u.ability == 'STAMINA':
                # The rules grant Stamina energy whenever a Move action is taken,
                # even if the unit cannot actually traverse a space.
                new_energy = min(32, new_energy + 1)
            new_positions[u.number-1] = dest
            detail = {'kind':'move','path':list(path),'from':start,'to':dest,
                      'position_delta':round(after-before,4),'shot_value':round(shot_value,4),
                      'opponent_risk_before':round(start_risk,4),'opponent_risk_after':round(end_risk,4),
                      'opponent_risk_delta':round(risk_delta,4),'threat_sources':risk_sources,
                      'objective_race_before':round(race_before,4),'objective_race_after':round(race_after,4),
                      'objective_race_delta':round(race_delta,4),'objective_race_detail':race_after_detail}
            return value, tuple(new_positions), tuple(new_abilities), new_energy, respawn_pending, detail

        value = _score_candidate(game,p,u,card,profile)
        if card.startswith('ABILITY_') and value > -1:
            new_abilities[u.number-1] = card.split('_',1)[1]
            detail = {'kind':'ability','ability':new_abilities[u.number-1]}
        elif card in ('REST','THINK'):
            gain = 3 if card == 'REST' else 5
            if u.ability == 'SMART': gain += 1
            new_energy = min(32,new_energy+gain)
            detail = {'kind':'energy','gain':gain}
        elif card == 'FLAG':
            detail = {'kind':'flag','points':2}
        elif card == 'GRENADE':
            grenade = _best_grenade_token(game,p,u,profile)
            detail = {'kind':'grenade','token':grenade[1] if grenade else None}
        return value, tuple(new_positions), tuple(new_abilities), new_energy, respawn_pending, detail
    finally:
        p.energy = old_energy


def make_competitive_plan(game,p,profile):
    """Beam search with stateful, shallow action-sequence evaluation."""
    available = sorted(list(sim.PLAYER_ACTION_DECK.elements()) + list(game.bid_cards[p.name]))
    audit = getattr(game,'card_value_log',None)
    diagnostics = getattr(game,'plan_diagnostic_log',None)
    original_positions = tuple(u.position for u in p.units)
    original_abilities = tuple(u.ability for u in p.units)
    original_energy = p.energy
    beam_width = 4
    original_respawn_pending = tuple(u in p.respawn_ready for u in p.units)
    beam = [(0.0, tuple(), tuple(0 for _ in p.units), tuple(available),
             original_positions, original_abilities, original_energy, original_respawn_pending, tuple())]
    try:
        for depth in range(game.action_count):
            expanded=[]
            for total,actions,counts,remaining,positions,abilities,energy,respawn_pending,details in beam:
                for card in sorted(set(remaining)):
                    for idx,u in enumerate(p.units):
                        if counts[idx] >= 2:
                            continue
                        value,np_,na_,ne_,new_pending,detail = _stateful_candidate(
                            game,p,u,card,profile,positions,abilities,energy,respawn_pending,depth)
                        # Small ordering bonuses only; the principal value now
                        # comes from evaluating later actions on updated state.
                        prior=[c for c,n in actions if n==u.number]
                        delta=0.0
                        if prior and card in {'SHOOT','QUICK_SHOT'} and any(c in {'STEP','WALK','RUN','DIVE'} for c in prior):
                            delta += 0.15
                        new_actions=actions+((card,u.number),)
                        new_counts=list(counts); new_counts[idx]+=1
                        new_remaining=list(remaining); new_remaining.remove(card)
                        expanded.append((total+value+delta,new_actions,tuple(new_counts),
                                         tuple(new_remaining),np_,na_,ne_,new_pending,
                                         details+({'card':card,'unit':u.number,'value':round(value,4),**detail},)))
            if not expanded:
                raise RuntimeError(f'No legal stateful plan continuation for {p.name}')
            # Stable deterministic ordering; keep a diverse set of state outcomes.
            expanded.sort(key=lambda x:(x[0],tuple((c,-n) for c,n in x[1])),reverse=True)
            # Deduplicate equivalent successor states to avoid a beam full of
            # permutations that lead to exactly the same hypothetical board.
            seen=set(); beam=[]
            for node in expanded:
                key=(node[2],node[3],node[4],node[5],node[6],node[7])
                if key in seen: continue
                seen.add(key); beam.append(node)
                if len(beam)>=beam_width: break
        best=beam[0]
        actions=best[1]
        # The state trace is aligned one-for-one with the selected action sequence.
        # Preserve the exact landing hex chosen by the evaluator; otherwise the
        # execution engine falls back to the thrower's current position.
        planned=[]
        for (card,unit_no),detail in zip(actions,best[8]):
            grenade_token=detail.get('token') if card=='GRENADE' else None
            planned.append(engine.PlannedAction(card,unit_no,grenade_token=grenade_token))
        if len(planned)!=game.action_count:
            raise RuntimeError(f'Could only assign {len(planned)} of {game.action_count} actions for {p.name}')
        if diagnostics is not None:
            diagnostics.append({'round':game.round_index+1,'player':p.name,'profile':profile.name,
                'planner':'movement_objective_aware_stateful_beam','beam_width':beam_width,
                'plan_utility':round(best[0],5),'actions':[{'card':c,'unit':n} for c,n in actions],
                'state_trace':list(best[8]),
                'top_alternative_plan_utility':round(beam[1][0],5) if len(beam)>1 else None,
                'gap_to_alternative':round(best[0]-beam[1][0],5) if len(beam)>1 else None})
        if audit is not None:
            selected=set(actions)
            # Log selected assignments in the same schema as v2.0.
            for card in sorted(set(available)):
                for unit in p.units:
                    val=_score_candidate(game,p,unit,card,profile)
                    audit.append({'round':game.round_index+1,'player':p.name,'profile':profile.name,
                        'unit':unit.number,'card':card,'base_utility':round(val,5),
                        'round_multiplier':1.0,'adjusted_utility':round(val,5),
                        'selected':(card,unit.number) in selected})
        return planned
    finally:
        for unit,pos,ability in zip(p.units,original_positions,original_abilities):
            unit.position=pos; unit.ability=ability
        p.energy=original_energy

# --- v2.5: card-aware bidding experiment --------------------------------------
# Bidding estimates the marginal value of the actual face-up cards in each slot.
# It also values initiative separately and prices bids in energy. Rules/auction
# mechanics remain entirely in the unchanged engine.

_BID_SCORE_CACHE={}
_BID_BASELINE_CACHE={}
_BID_GREEDY_CACHE={}
def _cached_bid_score(game,player,profile,card,unit):
    key=(id(game),player.name,game.round_index,card,unit.number)
    if key not in _BID_SCORE_CACHE:
        _BID_SCORE_CACHE[key]=_score_candidate(game,player,unit,card,profile)
    return _BID_SCORE_CACHE[key]

def _greedy_plan_value_for_cards(game, player, profile, cards):
    """Estimate best legal action assignment value for a card multiset.

    This is a bid-time approximation: greedily assign the highest-utility
    card/unit pair while respecting the player's action count and max 2 actions
    per unit. It does not mutate the board or consume cards.
    """
    cards=list(cards)
    if not cards:
        return 0.0
    candidates=[]
    for ci,card in enumerate(cards):
        best_unit=None; best_value=-1e9
        for unit in player.units:
            value=_cached_bid_score(game,player,profile,card,unit)
            if value>best_value:
                best_value=value; best_unit=unit.number
        candidates.append((best_value,ci,card,best_unit))
    candidates.sort(key=lambda x:(x[0],x[2],-x[3]),reverse=True)
    counts={u.number:0 for u in player.units}
    used=set(); total=0.0; chosen=[]
    for value,ci,card,unit_no in candidates:
        if len(chosen)>=game.action_count: break
        if ci in used or counts[unit_no]>=2: continue
        used.add(ci); counts[unit_no]+=1; total+=value
        chosen.append((card,unit_no,value))
    return total


def _cached_greedy_plan_value_for_cards(game, player, profile, cards):
    # Card order does not affect this value-only greedy assignment: the final
    # sort uses utility, card name, and unit number. Preserve multiplicity.
    key=(id(game),player.name,game.round_index,profile.name,tuple(sorted(cards)))
    if key not in _BID_GREEDY_CACHE:
        _BID_GREEDY_CACHE[key]=_greedy_plan_value_for_cards(game,player,profile,cards)
    return _BID_GREEDY_CACHE[key]


def _bid_slot_card_value(game, player, profile, slot):
    personal=list(sim.PLAYER_ACTION_DECK.elements())
    basekey=(id(game),player.name,game.round_index)
    if basekey not in _BID_BASELINE_CACHE:
        _BID_BASELINE_CACHE[basekey]=_cached_greedy_plan_value_for_cards(game,player,profile,personal)
    baseline=_BID_BASELINE_CACHE[basekey]
    with_slot=_cached_greedy_plan_value_for_cards(game,player,profile,personal+list(slot.cards))
    marginal=max(0.0,with_slot-baseline)
    # Per-card marginal estimates help explain whether one card or a combination
    # is driving the value. These are not independent additive values.
    individual=[]
    for card in slot.cards:
        value=_cached_greedy_plan_value_for_cards(game,player,profile,personal+[card])-baseline
        individual.append({'card':card,'marginal_estimate':round(value,4)})
    return marginal,individual


def choose_bid_for_player(game, player, profile, current_player_slot=None):
    """Choose slot and bid using the actual cards, initiative, and energy cost."""
    slots=sorted(game.bid_slots.values(),key=lambda x:x.number)
    n=len(slots); energy=player.energy; candidates=[]
    early_weights={'Aggressive':2.8,'Strategic':3.8,'Balanced':3.3}
    # Energy is valuable because it buys future initiative; price rises when
    # energy is low and eases when the player is near the track cap.
    energy_shadow={'Aggressive':0.105,'Strategic':0.145,'Balanced':0.125}[profile.name]
    low_energy_factor=1.0+max(0,12-energy)/24
    near_cap_factor=0.82 if energy>=27 else 1.0
    round_no=game.round_index+1
    active=engine.ROUND_SCORING.get(round_no,{})
    occupied_count=sum(1 for u in player.living_units() if u.position is not None)
    urgency=(0.40 if active else 0.12)+min(0.35,occupied_count*0.055)
    for slot in slots:
        if slot.bidder==player.name: continue
        floor=slot.bid_value if slot.bidder else -1
        legal=[v for v in engine.BID_VALUES if v>floor and v<=energy]
        if not legal: continue
        card_value,card_details=_bid_slot_card_value(game,player,profile,slot)
        early=(n-slot.number)/max(1,n-1)
        initiative=early_weights[profile.name]*early*(1.0+urgency)
        # Slightly discount card value when the slot grants more cards than can
        # be selected; marginal-plan estimate already handles most redundancy.
        utility=card_value+initiative
        for bid in legal:
            cost=bid*energy_shadow*low_energy_factor*near_cap_factor
            # A tiny preference for lower bids breaks otherwise equal choices.
            score=utility-cost-0.0005*bid
            candidates.append((score,-bid,-slot.number,slot.number,bid,card_value,initiative,card_details))
    if not candidates:
        return None
    best=max(candidates)
    decision={'round':round_no,'player':player.name,'profile':profile.name,
      'slot':best[3],'bid':best[4],'slot_cards':list(game.bid_slots[best[3]].cards),
      'estimated_card_marginal':round(best[5],4),'estimated_initiative':round(best[6],4),
      'estimated_total_utility':round(best[0],4),'card_details':best[7],
      'energy_before_bid':energy,'energy_shadow_price':round(energy_shadow*low_energy_factor*near_cap_factor,4)}
    if not hasattr(game,'bid_decision_log'): game.bid_decision_log=[]
    game.bid_decision_log.append(decision)
    return best[3],best[4]


BID_LOG_CAPTURE=[]
def _run_auction_v25(game,profiles,rng):
    # Ensure the selected decision log is present even if no decision was needed.
    if not hasattr(game,'bid_decision_log'): game.bid_decision_log=[]
    before=len(game.bid_decision_log)
    turns=_run_auction_v24(game,profiles,rng)
    BID_LOG_CAPTURE.extend(game.bid_decision_log[before:])
    return turns

_run_auction_v24=run_auction
run_auction=_run_auction_v25

_play_game_v24=play_game
def play_game(colors=('red','blue','yellow','green'),profile_names=None,seed=1):
    BID_LOG_CAPTURE.clear()
    _BID_SCORE_CACHE.clear(); _BID_BASELINE_CACHE.clear(); _BID_GREEDY_CACHE.clear()
    result=_play_game_v24(colors,profile_names,seed)
    result['bid_decision_log']=list(BID_LOG_CAPTURE)
    return result
