"""Paint Arena AI v2.7: empirically calibrated opponent-aware bidding.

Uses v2.6's bidding policy and applies a held-out-validated logistic intercept
calibration to the aggregate probability that a selected slot is challenged.
Calibration was fitted on scenarios 0-29 of the 40-scenario v2.6 audit and is
then evaluated on scenarios 30-39. No game rules or engine mechanics change.
"""
from __future__ import annotations
import math
import paint_arena_competitive_v26 as v26
from paint_arena_competitive_v26 import *

# Train-only (scenarios 0-29) logistic-intercept calibration.
# logit(p_calibrated) = logit(p_raw) + 3.352
CALIBRATION_LOGIT_OFFSET = 3.352

def calibrate_challenge_probability(raw_probability: float) -> float:
    p=min(0.999999,max(0.000001,float(raw_probability)))
    z=math.log(p/(1.0-p))+CALIBRATION_LOGIT_OFFSET
    z=max(-30.0,min(30.0,z))
    return 1.0/(1.0+math.exp(-z))

_raw_estimator=v26._opponent_challenge_estimate
_raw_choose=v26.choose_bid_for_player

def _calibrated_estimator(game,me,target_slot,our_bid,gross_by_player):
    raw,details=_raw_estimator(game,me,target_slot,our_bid,gross_by_player)
    if not hasattr(game,'_v27_raw_risks'): game._v27_raw_risks={}
    game._v27_raw_risks[(me.name,target_slot,our_bid)]=raw
    return calibrate_challenge_probability(raw),details

def choose_bid_for_player(game,player,profile,current_player_slot=None):
    result=_raw_choose(game,player,profile,current_player_slot)
    if result is not None and getattr(game,'bid_decision_log',None):
        slot,bid=result
        raw=getattr(game,'_v27_raw_risks',{}).get((player.name,slot,bid))
        decision=game.bid_decision_log[-1]
        if raw is not None:
            decision['raw_estimated_challenge_probability']=round(raw,4)
            decision['estimated_challenge_probability']=round(calibrate_challenge_probability(raw),4)
            decision['probability_calibration']='logistic_intercept_train_scenarios_0_29'
    return result

# The v2.6 planner and auction wrapper resolve these functions through the
# v2.6 module's globals and the v2.5 module's patched chooser, respectively.
v26._opponent_challenge_estimate=_calibrated_estimator
v26.choose_bid_for_player=choose_bid_for_player
v26.base.choose_bid_for_player=choose_bid_for_player

def play_game(*args,**kwargs):
    return v26.play_game(*args,**kwargs)
