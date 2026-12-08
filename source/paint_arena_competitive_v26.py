"""Paint Arena AI v2.6: opponent-aware auction policy.

Builds on v2.5 card-aware valuation. The rules engine and all game mechanics are
unchanged. This experimental bidder estimates opponent slot preferences,
energy-adjusted willingness to outbid, and the risk of losing a slot before the
auction closes. It chooses both slot and bid amount by expected utility.
"""
from __future__ import annotations
import math
import paint_arena_competitive_v25 as base
from paint_arena_competitive_v25 import *

# Reuse the v2.5 card evaluator and planner without altering them.
engine=base.engine
sim=base.sim
ai=base.ai
PROFILES=base.PROFILES

V26_BID_LOG=[]
# Experimental multiplier applied to estimated challenge-risk costs, not to probabilities.
RISK_PENALTY=1.0

def _profile_energy_shadow(profile, energy):
    base_price={'Aggressive':0.125,'Strategic':0.125,'Balanced':0.125,'Specialist':0.125,'Defensive':0.125,'Opportunistic':0.125,'Energy Efficient':0.125}[profile.name]
    low_factor=1.0+max(0,12-energy)/24
    cap_factor=0.82 if energy>=27 else 1.0
    return base_price*low_factor*cap_factor

def _gross_slot_utility(game, player, profile, slot):
    n=len(game.bid_slots)
    early=(n-slot.number)/max(1,n-1)
    early_weights={'Aggressive':3.3,'Strategic':3.3,'Balanced':3.3,'Specialist':3.3,'Defensive':3.3,'Opportunistic':3.3,'Energy Efficient':3.3}
    round_no=game.round_index+1
    active=engine.ROUND_SCORING.get(round_no,{})
    occupied=sum(1 for u in player.living_units() if u.position is not None)
    urgency=(0.40 if active else 0.12)+min(0.35,occupied*0.055)
    initiative=early_weights[profile.name]*early*(1.0+urgency)
    card_value, details=base._bid_slot_card_value(game,player,profile,slot)
    return card_value+initiative, card_value, initiative, details

def _softmax_probabilities(values, temperature=1.35):
    if not values: return {}
    mx=max(values.values())
    ex={k:math.exp(max(-30.0,(v-mx)/temperature)) for k,v in values.items()}
    den=sum(ex.values()) or 1.0
    return {k:v/den for k,v in ex.items()}

def _opponent_challenge_estimate(game, me, target_slot, our_bid, gross_by_player):
    """Estimate probability an opponent eventually challenges our chosen slot.

    Only players who are currently unplaced, plus the incumbent we would
    displace, are eligible to re-enter the auction. A softmax models slot
    preference; profile-specific energy prices and a willingness premium model
    whether they would pay to contest it. This is a decision heuristic, not a
    learned probability model.
    """
    slot=game.bid_slots[target_slot]
    eligible=[]
    for opp in game.players:
        if opp.name==me.name: continue
        held=next((s for s in game.bid_slots.values() if s.bidder==opp.name),None)
        if held is not None and held.number!=target_slot:
            continue
        # If this player is the incumbent, our bid displaces them and returns
        # their token to the queue; otherwise they are currently unplaced.
        eligible.append((opp,held is not None))
    no_challenge=1.0; details=[]
    for opp,is_incumbent in eligible:
        profile=base.PROFILES.get(getattr(gross_by_player.get(opp.name),'profile_name','').lower()) if False else None
        # Profiles are passed in via the game-level mapping captured by caller.
        opp_profile=game._v26_profiles[opp.name]
        opp_energy=opp.energy
        shadow=_profile_energy_shadow(opp_profile,opp_energy)
        gross_values={}
        for s in game.bid_slots.values():
            if s.number==target_slot:
                floor=our_bid
            else:
                floor=s.bid_value if s.bidder else -1
            legal=[v for v in engine.BID_VALUES if v>floor and v<=opp_energy]
            if not legal: continue
            g,_,_,_=_gross_slot_utility(game,opp,opp_profile,s)
            min_cost=legal[0]*shadow
            gross_values[s.number]=g-min_cost
        if target_slot not in gross_values:
            details.append({'opponent':opp.name,'eligible':True,'probability':0.0,'reason':'cannot afford legal outbid'})
            continue
        probs=_softmax_probabilities(gross_values)
        target_preference=probs.get(target_slot,0.0)
        alternatives=[v for k,v in gross_values.items() if k!=target_slot]
        best_alt=max(alternatives) if alternatives else 0.0
        target_net=gross_values[target_slot]
        preference_gap=target_net-best_alt
        # Strategic opponents are more selective; aggressive opponents accept
        # more marginal contests. Incumbents have a modest commitment premium.
        willingness={'Aggressive':0.65,'Strategic':0.65,'Balanced':0.65,'Specialist':0.65,'Defensive':0.65,'Opportunistic':0.65,'Energy Efficient':0.65}[opp_profile.name]
        if is_incumbent: willingness+=0.65
        # Translate preference advantage into an energy willingness threshold.
        willingness_energy=max(0.0,(preference_gap+willingness)/max(shadow,0.025))
        max_legal=max([v for v in engine.BID_VALUES if v>our_bid and v<=opp_energy],default=-1)
        if max_legal<0:
            contest_prob=0.0
        else:
            # Smoothly decline challenge probability as our bid exceeds estimated WTP.
            z=(willingness_energy-our_bid)/2.8
            contest_prob=1.0/(1.0+math.exp(max(-30.0,min(30.0,-z))))
            if our_bid>=max_legal: contest_prob=0.0
        p=max(0.0,min(0.98,target_preference*contest_prob))
        no_challenge*=1.0-p
        details.append({'opponent':opp.name,'incumbent_displaced':is_incumbent,
            'target_preference':round(target_preference,4),'preference_gap':round(preference_gap,4),
            'estimated_willingness_energy':round(willingness_energy,3),
            'challenge_probability':round(p,4),'energy':opp_energy})
    return 1.0-no_challenge,details

def choose_bid_for_player(game, player, profile, current_player_slot=None):
    slots=sorted(game.bid_slots.values(),key=lambda x:x.number)
    candidates=[]; energy=player.energy
    # Keep a profile map available to the pure opponent-response estimator.
    game._v26_profiles=game._v26_profiles if hasattr(game,'_v26_profiles') else {}
    # The competitive module's play_game wrapper supplies all player profiles.
    game._v26_profiles[player.name]=profile
    for opp in game.players:
        if opp.name!=player.name and opp.name not in game._v26_profiles:
            game._v26_profiles[opp.name]=base.PROFILES['balanced']
    for slot in slots:
        if slot.bidder==player.name: continue
        floor=slot.bid_value if slot.bidder else -1
        legal=[v for v in engine.BID_VALUES if v>floor and v<=energy]
        if not legal: continue
        gross,card_value,initiative,card_details=_gross_slot_utility(game,player,profile,slot)
        shadow=_profile_energy_shadow(profile,energy)
        for bid in legal:
            risk,opponent_details=_opponent_challenge_estimate(game,player,slot.number,bid,None)
            # A failed hold means losing the intended slot and often paying again.
            # Discount by the value over the best currently feasible alternative.
            alt_values=[]
            for alt in slots:
                if alt.number==slot.number or alt.bidder==player.name: continue
                alt_floor=alt.bid_value if alt.bidder else -1
                alt_legal=[v for v in engine.BID_VALUES if v>alt_floor and v<=energy]
                if alt_legal:
                    ag,_,_,_=_gross_slot_utility(game,player,profile,alt)
                    alt_values.append(ag-alt_legal[0]*shadow)
            best_alt=max(alt_values) if alt_values else 0.0
            hold_value=gross-bid*shadow
            replacement_loss=max(0.0,hold_value-best_alt)
            expected_rebid_cost=risk*min(3.0, max(0.0, (bid+1)*shadow))
            score=hold_value-RISK_PENALTY*(risk*replacement_loss+expected_rebid_cost)-0.0005*bid
            candidates.append({'score':score,'slot':slot.number,'bid':bid,'gross':gross,
                'card_value':card_value,'initiative':initiative,'risk':risk,
                'replacement_loss':replacement_loss,'expected_rebid_cost':expected_rebid_cost,
                'shadow':shadow,'card_details':card_details,'opponents':opponent_details,
                'best_alternative':best_alt})
    if not candidates: return None
    best=max(candidates,key=lambda x:(x['score'],-x['bid'],-x['slot']))
    decision={'round':game.round_index+1,'player':player.name,'profile':profile.name,
        'slot':best['slot'],'bid':best['bid'],'slot_cards':list(game.bid_slots[best['slot']].cards),
        'estimated_card_marginal':round(best['card_value'],4),
        'estimated_initiative':round(best['initiative'],4),
        'estimated_total_utility':round(best['score'],4),
        'estimated_challenge_probability':round(best['risk'],4),
        'estimated_replacement_loss':round(best['replacement_loss'],4),
        'expected_rebid_cost':round(best['expected_rebid_cost'],4),
        'energy_before_bid':energy,'energy_shadow_price':round(best['shadow'],4),
        'best_alternative_utility':round(best['best_alternative'],4),
        'card_details':best['card_details'],'opponent_estimates':best['opponents'],
        'candidate_evaluations':[{'slot':c['slot'],'bid':c['bid'],'score':round(c['score'],4),
            'challenge_probability':round(c['risk'],4)} for c in candidates]}
    if not hasattr(game,'bid_decision_log'): game.bid_decision_log=[]
    game.bid_decision_log.append(decision)
    return best['slot'],best['bid']

# Patch the v2.5 auction entrypoint while retaining its exact queue/displacement mechanics.
base.choose_bid_for_player=choose_bid_for_player
_run_auction=base.run_auction

def run_auction(game,profiles,rng):
    game._v26_profiles=dict(profiles)
    game.bid_decision_log=[]
    return _run_auction(game,profiles,rng)

base.run_auction=run_auction
_play_game=base.play_game
def play_game(colors=('red','blue','yellow','green'),profile_names=None,seed=1):
    V26_BID_LOG.clear()
    result=_play_game(colors,profile_names,seed)
    V26_BID_LOG.extend(result.get('bid_decision_log',[]))
    result['bid_decision_log']=list(V26_BID_LOG)
    return result
