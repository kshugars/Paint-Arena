"""Paint Arena AI v2.9 experimental whole-game energy management.

Builds on v2.8 without changing game rules, card effects, auction mechanics,
execution order, or the calibrated opponent-challenge model. Changes only AI
energy valuation in bidding and action planning.
"""
from __future__ import annotations
import paint_arena_competitive_v28 as v28

v27 = v28.calibrated
v26 = v27.v26
base = v26.base
engine = base.engine

# Dynamic energy price: reserves matter more when low and early in the game;
# marginal value declines near the 32-energy cap and as the game ends.
ENERGY_PRICE = {'Aggressive': 0.105, 'Strategic': 0.145, 'Balanced': 0.125}
ENERGY_SCARCITY_THRESHOLD = 14
ENERGY_CAP_SOFT_START = 24
ENERGY_HORIZON_FLOOR = 0.68

def energy_shadow_price(profile, energy: int, round_no: int) -> float:
    core = ENERGY_PRICE[profile.name]
    scarcity = 1.0 + max(0, ENERGY_SCARCITY_THRESHOLD - energy) / 22.0
    remaining_fraction = max(0.0, min(1.0, (9 - round_no) / 8.0))
    horizon = ENERGY_HORIZON_FLOOR + (1.0 - ENERGY_HORIZON_FLOOR) * remaining_fraction
    if energy < ENERGY_CAP_SOFT_START:
        cap_factor = 1.0
    else:
        cap_factor = max(0.35, 1.0 - 0.065 * (energy - (ENERGY_CAP_SOFT_START - 1)))
    return core * scarcity * horizon * cap_factor

# Keep references to v2.8 functions so the policy can be audited/restored.
_original_shadow = v26._profile_energy_shadow
_original_choose_bid = v26.choose_bid_for_player
_original_score_candidate = base._score_candidate
_original_stateful_candidate = base._stateful_candidate
_current_game = None

def _bid_shadow(profile, energy):
    round_no = max(1, getattr(_current_game, 'round_index', 0) + 1)
    return energy_shadow_price(profile, energy, round_no)

def _choose_bid(game, player, profile, current_player_slot=None):
    global _current_game
    _current_game = game
    return _original_choose_bid(game, player, profile, current_player_slot)

def _score_candidate(game, player, unit, card, profile, audit=None):
    value = _original_score_candidate(game, player, unit, card, profile, audit)
    if card in ('REST', 'THINK'):
        printed_gain = (5 if card == 'THINK' else 3) + (1 if unit.ability == 'SMART' else 0)
        actual_gain = min(printed_gain, max(0, 32 - player.energy))
        old_estimate = profile.energy_weight * actual_gain * 0.12
        new_estimate = actual_gain * energy_shadow_price(profile, player.energy, game.round_index + 1)
        value += new_estimate - old_estimate
    return value

def _stateful_candidate(game, player, unit, card, profile, positions, abilities,
                        energy, respawn_pending, depth):
    result = _original_stateful_candidate(game, player, unit, card, profile,
                                          positions, abilities, energy,
                                          respawn_pending, depth)
    value, new_positions, new_abilities, new_energy, new_pending, detail = result
    gained = max(0, new_energy - energy)
    # REST/THINK are already repriced in _score_candidate above. Credit only
    # movement-generated energy here to avoid double-counting recovery cards.
    if gained and card not in ('REST', 'THINK'):
        value += gained * energy_shadow_price(profile, energy, game.round_index + 1)
    return value, new_positions, new_abilities, new_energy, new_pending, detail

# Lightweight round-level diagnostics. These methods only observe state; they
# do not consume randomness or alter game decisions.
Game = engine.PaintArenaGame
_original_begin = Game.begin_bidding
_original_finalize = Game.finalize_bidding
_original_cleanup = Game.score_and_cleanup
_original_resolve_gain_energy = engine.sim.resolve_gain_energy
_AUDIT = []
_CURRENT_GAME = None

def _audited_resolve_gain_energy(owner, unit, amount, action):
    before = owner.energy
    out = _original_resolve_gain_energy(owner, unit, amount, action)
    game = _CURRENT_GAME
    if game is not None:
        requested = amount + (1 if unit.ability == 'SMART' else 0)
        actual = owner.energy - before
        game.energy_gain_details.append({'round': game.round_index + 1, 'player': owner.name,
            'unit': unit.number, 'ability': unit.ability, 'card': action,
            'energy_before': before, 'requested_gain': requested, 'actual_gain': actual,
            'cap_waste': requested - actual})
    return out

def _begin_bidding(self):
    global _CURRENT_GAME
    _CURRENT_GAME = self
    if not hasattr(self, 'energy_gain_details'):
        self.energy_gain_details = []
    if not hasattr(self, 'energy_audit'):
        self.energy_audit = []
    self.energy_audit.append({'round': self.round_index + 1, 'phase': 'pre_auction',
                              'energy': {p.name: p.energy for p in self.players}})
    return _original_begin(self)

def _finalize_bidding(self):
    before = {p.name: p.energy for p in self.players}
    result = _original_finalize(self)
    self.energy_audit.append({'round': self.round_index + 1, 'phase': 'post_auction',
        'energy': {p.name: p.energy for p in self.players},
        'bid_spend': {p.name: before[p.name] - p.energy for p in self.players}})
    return result

def _score_and_cleanup(self):
    after_actions = {p.name: p.energy for p in self.players}
    result = _original_cleanup(self)
    self.energy_audit.append({'round': self.round_index, 'phase': 'post_execution',
                              'energy': after_actions})
    if self.game_over:
        energy_events = []
        for event in self.events:
            data = getattr(event, 'data', {}) or {}
            if 'energy_gained' in data or 'amount' in data and 'Energy gained' in getattr(event, 'detail', ''):
                energy_events.append({'phase': event.phase, 'player': event.player,
                                      'detail': event.detail, 'data': data})
        _AUDIT.append({'rounds': list(self.energy_audit), 'energy_events': energy_events,
                       'energy_gain_details': list(getattr(self, 'energy_gain_details', [])),
                       'bid_decisions': list(getattr(self, 'bid_decision_log', []))})
    return result

# Apply patches once at module import.
v26._profile_energy_shadow = _bid_shadow
v26.choose_bid_for_player = _choose_bid
base.choose_bid_for_player = _choose_bid
base._score_candidate = _score_candidate
base._stateful_candidate = _stateful_candidate
Game.begin_bidding = _begin_bidding
Game.finalize_bidding = _finalize_bidding
Game.score_and_cleanup = _score_and_cleanup
engine.sim.resolve_gain_energy = _audited_resolve_gain_energy

def play_game(*args, **kwargs):
    before = len(_AUDIT)
    result = v28.play_game(*args, **kwargs)
    result['energy_audit'] = _AUDIT[before] if len(_AUDIT) > before else None
    result['energy_management'] = 'v2.9_dynamic_whole_game'
    return result

def get_energy_audit():
    return list(_AUDIT)

# Expose v2.8's controls and profile catalog for compatibility.
set_risk_penalty = v28.set_risk_penalty
get_risk_penalty = v28.get_risk_penalty
PROFILES = base.PROFILES
