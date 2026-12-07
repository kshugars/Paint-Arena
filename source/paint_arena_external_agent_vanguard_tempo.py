"""
Vanguard Tempo — independent Paint Arena agent adapter.

Strategic identity:
- Tempo & Horizon Context: evaluate the current round, remaining scoring horizon,
  score position, energy, and surviving-unit capacity together.
- Marginal initiative bidding: price slot order and card capacity against the
  energy that remains available for later rounds.
- Pass-aware action planning: front-load actions whose value decays when rivals
  move first; retain later actions for flexible/recoverable value.
- Late-round energy taper: spend stored energy more freely as the game closes.
- Attrition stabilization: protect scarce surviving units and avoid plans that
  depend on eliminated units.

This module uses only the public game state and rules-engine methods. It does not
import or inspect any competitive AI implementation.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from types import MethodType
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import paint_arena_engine_v19 as engine
sim = engine.sim

AGENT_NAME = "Vanguard Tempo"
AGENT_VERSION = "1.0.0"

DEFAULT_CONFIG = {
    "initiative_weight": 2.4,
    "slot_card_weight": 1.15,
    "scoring_weight": 3.2,
    "elimination_weight": 2.6,
    "safety_weight": 1.8,
    "energy_reserve_early": 8,
    "energy_reserve_late": 2,
    "pass_decay_weight": 1.5,
}

@dataclass
class TempoHorizon:
    round_no: int
    rounds_left: int
    energy: int
    alive_units: int
    total_units: int
    alive_ratio: float
    score_gap: float
    mode: str
    energy_shadow_price: float

class VanguardTempo:
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = dict(DEFAULT_CONFIG)
        if config:
            self.config.update(config)
        self.last_decision: Dict[str, Any] = {}
        self._originals: Dict[int, Dict[str, Any]] = {}

    @staticmethod
    def _name(player: Any) -> str:
        return player.name

    def _context(self, game: Any, player: Any) -> TempoHorizon:
        round_no = max(1, min(8, int(game.round_index) + 1))
        rounds_left = 9 - round_no
        units = list(player.units)
        alive = sum(1 for u in units if u.alive and u.position is not None)
        ratio = alive / max(1, len(units))
        opponents = [p for p in game.players if p.name != player.name]
        lead = player.points - max((p.points for p in opponents), default=player.points)
        if ratio <= 0.5:
            mode = "stabilize_and_reposition"
        elif round_no >= 6 or rounds_left <= 3:
            mode = "harvest_and_closeout"
        elif lead < -8:
            mode = "contest_and_accelerate"
        else:
            mode = "tempo_and_horizon"
        reserve = (self.config["energy_reserve_early"] if round_no <= 4
                   else self.config["energy_reserve_late"])
        # Energy is more valuable early, but less valuable near the final scoring.
        horizon_factor = (rounds_left / 8.0) ** 0.75
        shadow = 0.20 + 0.55 * horizon_factor
        if ratio <= 0.5:
            shadow *= 0.82
        if lead < -8:
            shadow *= 0.82
        return TempoHorizon(
            round_no, rounds_left, int(player.energy), alive, len(units), ratio,
            float(lead), mode, shadow
        )

    @staticmethod
    def _card_value(card: str, ctx: TempoHorizon) -> float:
        c = card.upper()
        values = {
            "FLAG": 5.4, "QUICK_SHOT": 5.2, "GRENADE": 4.8,
            "MOVE_AND_SHOOT": 5.0, "SHOOT_AND_MOVE": 4.9,
            "DIVE": 4.3, "RUN": 4.0, "SHOOT": 3.7, "THINK": 3.4,
            "STEP": 3.1, "WALK": 3.0, "REST": 2.8,
            "ABILITY_ACCURACY": 3.8, "ABILITY_DODGE": 3.7,
            "ABILITY_FAST": 3.6, "ABILITY_SMART": 3.2,
            "ABILITY_SNEAKY": 3.7, "ABILITY_STAMINA": 3.4,
        }
        value = values.get(c, 0.0)
        if c in ("REST", "THINK"):
            value += max(0, 14 - ctx.energy) * 0.12 * (ctx.rounds_left / 8)
        if c in ("FLAG", "QUICK_SHOT", "GRENADE", "SHOOT", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE"):
            value += 0.35 if ctx.mode == "contest_and_accelerate" else 0.0
        if c.startswith("ABILITY_") and ctx.round_no >= 7:
            value -= 1.25
        if c in ("RUN", "DIVE", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE") and ctx.alive_ratio <= 0.5:
            value -= 0.35
        return value

    def choose_bid_for_player(self, game: Any, player: Any) -> Optional[Tuple[int, int]]:
        """Return a legal (slot_number, bid_value) for the engine's auction loop."""
        ctx = self._context(game, player)
        open_slots = [s for s in sorted(game.bid_slots.values(), key=lambda x: x.number)
                      if s.bidder is None]
        candidates = open_slots
        if not candidates:
            # Only when every slot is occupied (normally after being outbid),
            # consider displacing the lowest-value affordable occupied slot.
            candidates = [s for s in sorted(game.bid_slots.values(), key=lambda x: x.number)
                          if s.bidder != player.name]
        if not candidates:
            return None

        options = []
        reserve = (self.config["energy_reserve_early"] if ctx.round_no <= 4
                   else self.config["energy_reserve_late"])
        # In the last rounds, preserving energy has sharply reduced value.
        reserve = min(reserve, max(0, 2 * (ctx.rounds_left - 1)))
        spendable = max(0, player.energy - reserve)
        for slot in candidates:
            floor = slot.bid_value if slot.bidder is not None else -1
            legal = [v for v in engine.BID_VALUES if v > floor and v <= player.energy]
            if not legal:
                continue
            min_bid = legal[0]
            # Card capacity and actual drawn card mix matter, not capacity alone.
            card_strength = sum(self._card_value(c, ctx) for c in slot.cards)
            card_strength /= max(1, slot.capacity)
            firstness = (len(game.players) - slot.number) / max(1, len(game.players)-1)
            lastness = (slot.number - 1) / max(1, len(game.players)-1)
            initiative = self.config["initiative_weight"] * (
                firstness * (0.55 + 0.45 * (ctx.round_no <= 4))
                - 0.28 * lastness
            )
            card_term = self.config["slot_card_weight"] * slot.capacity * 0.78
            if ctx.mode == "harvest_and_closeout":
                initiative *= 0.78
                card_term *= 1.12
            utility = initiative + card_term + 0.30 * card_strength
            # Bid only from energy above the reserve unless the slot is unusually valuable.
            cost = min_bid * ctx.energy_shadow_price
            if min_bid > spendable:
                cost += (min_bid - spendable) * (ctx.energy_shadow_price + 0.65)
            net = utility - cost
            options.append((net, utility, -min_bid, -slot.number, slot.number, min_bid))
        if not options:
            return None
        best = max(options)
        # If energy is tight, accept the cheapest legal slot rather than fail auction.
        if best[0] < -1.5:
            cheapest = min(options, key=lambda x: (x[5], -x[1], x[4]))
            best = cheapest
        self.last_decision = {
            "phase": "BIDDING", "player": player.name, "round": ctx.round_no,
            "mode": ctx.mode, "slot": best[4], "bid": best[5],
            "energy_before": player.energy, "reserve": reserve,
            "rationale": "Marginal slot initiative/card value weighed against horizon-adjusted energy cost."
        }
        return best[4], best[5]

    def _scoring_value(self, game: Any, pos: Tuple[int, int], round_no: int) -> float:
        scoring = engine.ROUND_SCORING.get(round_no, {})
        color = game.board.scoring_colors.get(pos)
        value = 0.0
        if color in scoring:
            value += 4.0 + scoring[color]
        # Keep the next two scoring rounds in view without overcommitting.
        for future in range(round_no + 1, min(9, round_no + 3)):
            future_pts = engine.ROUND_SCORING.get(future, {}).get(color, 0)
            if future_pts:
                value += future_pts * (0.36 / (future - round_no))
        active = [c for c, col in game.board.scoring_colors.items()
                  if col in scoring]
        if active:
            nearest = min(sim.hex_distance(pos, c) for c in active)
            value += max(0, 3 - nearest) * 0.42
        return value

    def _safety_value(self, game: Any, player: Any, unit: Any,
                      destination: Tuple[int, int]) -> float:
        occupied = game.occupied() - ({unit.position} if unit.position is not None else set())
        exposed = covered = 0
        for enemy_player in game.players:
            if enemy_player.name == player.name:
                continue
            for enemy in enemy_player.living_units():
                line = game.board.shooting_line(enemy.position, destination)
                if not line or game.board.shot_blocked_by_wall_or_unit(line, occupied):
                    continue
                if game.board.cover_barrel(line) is not None:
                    covered += 1
                else:
                    exposed += 1
        return self.config["safety_weight"] * (0.75 * covered - 0.62 * exposed)

    def _position_value(self, game: Any, player: Any, unit: Any,
                        pos: Tuple[int, int], ctx: TempoHorizon) -> float:
        score = self._scoring_value(game, pos, ctx.round_no)
        score += self._safety_value(game, player, unit, pos)
        if ctx.alive_ratio <= 0.5:
            score *= 1.15
        return score

    def _movement_paths(self, game: Any, player: Any, unit: Any, card: str) -> List[List[Tuple[int, int]]]:
        if not unit.alive or unit.position is None:
            return [[]]
        card = card.upper()
        steps = {
            "WALK": 2 if unit.ability == "FAST" else 1,
            "RUN": 2, "DIVE": 3, "STEP": 1,
            "MOVE_AND_SHOOT": 1, "SHOOT_AND_MOVE": 1,
        }.get(card, 0)
        if steps == 0:
            return [[]]
        occupied = game.occupied() - {unit.position}
        start = unit.position
        paths: List[List[Tuple[int, int]]] = [[]]
        if card == "DIVE":
            for direction in sim.HEX_DIRECTIONS:
                path: List[Tuple[int, int]] = []
                cur = start
                for _ in range(steps):
                    nxt = sim.hex_add(cur, direction)
                    if not game.board.can_step(cur, nxt, occupied):
                        break
                    path.append(nxt)
                    cur = nxt
                if path:
                    paths.append(path)
        else:
            frontier = [(start, [])]
            seen = {start}
            for pos, path in frontier:
                if len(path) >= steps:
                    continue
                for nxt in sorted(sim.neighbors(pos), key=lambda cell: game._player_frame_key(player, cell)):
                    if nxt in seen or not game.board.can_step(pos, nxt, occupied):
                        continue
                    seen.add(nxt)
                    new_path = path + [nxt]
                    paths.append(new_path)
                    frontier.append((nxt, new_path))
        return paths

    def choose_move_path(self, game: Any, player: Any, unit: Any, card: str) -> List[Tuple[int, int]]:
        ctx = self._context(game, player)
        paths = self._movement_paths(game, player, unit, card)
        if not paths:
            return []
        # Engine executes the longest legal path for each movement card.
        max_len = max(map(len, paths))
        candidates = [p for p in paths if len(p) == max_len]
        if not candidates:
            return []
        start = unit.position
        def score(path: List[Tuple[int, int]]) -> float:
            dest = path[-1] if path else start
            value = self._position_value(game, player, unit, dest, ctx)
            # Small continuation value rewards lanes that remain useful next pass.
            if path:
                value += 0.12 * self._scoring_value(game, dest, min(8, ctx.round_no + 1))
            return value
        best_value = max(score(p) for p in candidates)
        tied = [p for p in candidates if abs(score(p) - best_value) < 1e-9]
        return max(tied, key=lambda p: game._player_frame_key(player, p[-1] if p else start))

    def _target_value(self, game: Any, player: Any, enemy: Any, target: Any,
                      chance: float, distance_between: int) -> float:
        ability_bonus = {
            "ACCURACY": 0.9, "DODGE": 0.75, "FAST": 0.55, "SMART": 0.7,
            "SNEAKY": 0.85, "STAMINA": 0.6,
        }.get(target.ability, 0.0)
        opponent_lead = enemy.points - player.points
        threat = max(0.0, opponent_lead) * 0.045
        fragility = 1.0 + (0.20 if target.number == 1 else 0.0)
        if target.position in game.board.scoring_colors:
            fragility += 0.5
        return chance * (4.2 + ability_bonus + threat) * fragility - 0.06 * distance_between

    def _exact_shot_chance(self, game: Any, shooter: Any, target: Any,
                           line: Sequence[Tuple[int, int]], dice_rate: int) -> float:
        between = max(0, len(line) - 2)
        cover = game.board.behind_cover(list(line))
        base = between * dice_rate
        dice = sim.adjusted_shoot_dice(
            base, accuracy=shooter.ability == "ACCURACY",
            dodge=(target.ability == "DODGE" and not cover)
        )
        if dice == 0:
            return 1.0
        # A roll succeeds only when every die is BLANK.
        success_face_count = 3 if cover else 5
        return (success_face_count / 6.0) ** dice

    def _rank_shot_candidates(self, game: Any, player: Any, shooter: Any,
                              candidates: List[Tuple[Any, ...]], dice_rate: int) -> List[Tuple[Any, ...]]:
        ranked = []
        for item in candidates:
            chance, neg_between, ability_flag, enemy, target = item
            line = game.board.shooting_line(shooter.position, target.position)
            if line is None:
                continue
            exact = self._exact_shot_chance(game, shooter, target, line, dice_rate)
            between = max(0, len(line) - 2)
            value = self._target_value(game, player, enemy, target, exact, between)
            ranked.append((value, exact, item))
        ranked.sort(key=lambda x: (x[0], x[1],
                                   game._player_frame_key(player, x[2][4].position),
                                   -x[2][4].number, x[2][3].color), reverse=True)
        return [x[2] for x in ranked]

    def _grenade_probability(self, game: Any, thrower: Any, target: Any,
                             token: Tuple[int, int]) -> float:
        dice = sim.grenade_dice_for_target(token, target.position)
        if dice is None or game.board.grenade_wall_blocks(token, target.position):
            return 0.0
        line = sim.hex_line(token, target.position)
        cover = game.board.behind_cover(line)
        return (1.0 if dice == 0 else ((3.0 if cover else 5.0) / 6.0) ** dice)

    def choose_grenade_token(self, game: Any, player: Any, thrower: Any) -> Tuple[int, int]:
        candidates = sorted(
            (pos for pos in game.board.cells
             if game.board.can_place_grenade(thrower.position, pos)),
            key=lambda pos: game._player_frame_key(player, pos)
        )
        if not candidates:
            return thrower.position
        best = None
        for token in candidates:
            utility = 0.0
            for owner in game.players:
                for target in owner.living_units():
                    chance = self._grenade_probability(game, thrower, target, token)
                    if chance <= 0:
                        continue
                    # Friendly fire is deliberately priced, not ignored.
                    if owner.name == player.name:
                        utility -= chance * (4.4 + (0.7 if target.position in game.board.scoring_colors else 0))
                    else:
                        utility += chance * (4.5 + (0.6 if target.ability else 0))
            # Slightly prefer tokens that are close to several enemy units.
            if best is None or utility > best[0]:
                best = (utility, token)
        return best[1] if best else thrower.position

    def _ability_value(self, game: Any, player: Any, unit: Any,
                       ability: str, ctx: TempoHorizon) -> float:
        if unit.ability == ability:
            return -2.0
        if ctx.round_no >= 7:
            horizon = 0.35
        else:
            horizon = min(1.0, ctx.rounds_left / 5.0)
        weights = {
            "ACCURACY": 2.6 if self._has_shot(game, player, unit) else 1.6,
            "DODGE": 2.0, "FAST": 2.3, "SMART": 1.6 + max(0, 16-player.energy)*0.06,
            "SNEAKY": 2.1, "STAMINA": 1.9,
        }
        value = weights.get(ability, 1.0) * horizon
        if ability == "SMART" and player.energy >= 27:
            value *= 0.5
        if ability == "STAMINA" and player.energy >= 30:
            value *= 0.65
        return value

    def _has_shot(self, game: Any, player: Any, unit: Any) -> bool:
        if not unit.alive or unit.position is None:
            return False
        return bool(game._available_shoot_targets(player, unit, 1))

    def _card_unit_value(self, game: Any, player: Any, unit: Any,
                         card: str, ctx: TempoHorizon) -> float:
        c = card.upper()
        if unit in player.respawn_ready:
            return 4.4 if c in ("REST", "THINK", "FLAG") else 1.2
        if not unit.alive or unit.position is None:
            return -5.0
        if c in ("WALK", "RUN", "DIVE", "STEP", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE"):
            path = self.choose_move_path(game, player, unit, c)
            if not path:
                move_gain = 0.0
            else:
                move_gain = self._position_value(game, player, unit, path[-1], ctx) - self._position_value(game, player, unit, unit.position, ctx)
            stamina = 0.55 if unit.ability == "STAMINA" else 0.0
            smart = 0.35 if c == "STEP" and unit.ability == "SMART" else 0.0
            attack = 0.0
            if c in ("MOVE_AND_SHOOT", "SHOOT_AND_MOVE"):
                attack = self._best_shot_value(game, player, unit, 2)
            return 1.4 + move_gain + stamina + smart + attack
        if c in ("SHOOT", "QUICK_SHOT"):
            rate = 2 if c == "QUICK_SHOT" else 1
            return self._best_shot_value(game, player, unit, rate) * (1.55 if c == "QUICK_SHOT" else 1.0)
        if c == "GRENADE":
            token = self.choose_grenade_token(game, player, unit)
            value = 0.0
            for owner in game.players:
                for target in owner.living_units():
                    chance = self._grenade_probability(game, unit, target, token)
                    value += chance * (4.2 if owner.name != player.name else -4.5)
            return value
        if c in ("REST", "THINK"):
            amount = 3 if c == "REST" else 5
            actual = min(32-player.energy, amount + (1 if unit.ability == "SMART" else 0))
            return actual * ctx.energy_shadow_price + (0.15 if ctx.energy < 10 else 0)
        if c == "FLAG":
            return 2.0 * 1.75
        if c.startswith("ABILITY_"):
            return self._ability_value(game, player, unit, c.split("_", 1)[1], ctx)
        return -1.0

    def _best_shot_value(self, game: Any, player: Any, unit: Any, rate: int) -> float:
        candidates = game._available_shoot_targets(player, unit, rate)
        if not candidates:
            return 0.0
        ranked = self._rank_shot_candidates(game, player, unit, candidates, rate)
        if not ranked:
            return 0.0
        best = 0.0
        for index, item in enumerate(ranked[:2 if rate == 2 else 1]):
            enemy, target = item[3], item[4]
            line = game.board.shooting_line(unit.position, target.position)
            chance = self._exact_shot_chance(game, unit, target, line, rate)
            best += self._target_value(game, player, enemy, target, chance,
                                       max(0, len(line)-2)) * (1.0 if index == 0 else 0.72)
        return best

    def plan_actions(self, game: Any, player: Any) -> List[Any]:
        """Build exactly the engine-required number of legal, single-use actions."""
        ctx = self._context(game, player)
        available = Counter(sim.PLAYER_ACTION_DECK)
        available.update(game.bid_cards[player.name])
        cards = list(available.elements())
        action_count = game.action_count
        if len(cards) < action_count:
            raise RuntimeError(f"Engine exposes {len(cards)} cards but requires {action_count} actions")
        unit_counts = Counter()
        chosen: List[Tuple[float, str, int]] = []
        remaining = Counter(available)
        # A respawn-ready unit consumes its first assigned action to re-enter play.
        # Reserve the least valuable available cards for those mandatory actions.
        respawn_units = [u for u in player.units if u in player.respawn_ready]
        for unit in respawn_units[:action_count]:
            expendable = [(self._card_value(card, ctx), card)
                          for card, count in remaining.items() if count > 0]
            if not expendable:
                break
            _, card = min(expendable, key=lambda item: (item[0], item[1]))
            chosen.append((-1.0, card, unit.number))
            remaining[card] -= 1
            unit_counts[unit.number] += 1
        for _ in range(action_count - len(chosen)):
            options = []
            for card, count in remaining.items():
                if count <= 0:
                    continue
                for unit in player.units:
                    if unit_counts[unit.number] >= 2:
                        continue
                    value = self._card_unit_value(game, player, unit, card, ctx)
                    # Prefer not to waste the first pass on an inert/eliminated unit.
                    if unit in player.respawn_ready:
                        value += 0.35
                    # Slightly favor actions on units not yet assigned, preserving flexibility.
                    value += 0.18 if unit_counts[unit.number] == 0 else 0.0
                    options.append((value, card, unit.number))
            if not options:
                raise RuntimeError("Unable to fill the engine's exact action count under the two-action-per-unit limit")
            options.sort(key=lambda x: (x[0], -x[2], x[1]), reverse=True)
            value, card, unit_no = options[0]
            chosen.append((value, card, unit_no))
            remaining[card] -= 1
            unit_counts[unit_no] += 1

        # Pass-aware sequencing: execute high decay/tempo actions earlier.
        respawn_first = {u.number for u in respawn_units[:action_count]}
        def pass_priority(item: Tuple[float, str, int]) -> Tuple[float, float, int, str]:
            value, card, unit_no = item
            c = card.upper()
            urgency = {
                "MOVE_AND_SHOOT": 2.2, "SHOOT_AND_MOVE": 2.0,
                "QUICK_SHOT": 1.8, "SHOOT": 1.5, "GRENADE": 1.45,
                "DIVE": 1.25, "RUN": 1.15, "WALK": 1.0, "STEP": 0.95,
                "FLAG": 0.8, "THINK": 0.45, "REST": 0.4,
            }.get(c, 0.35 if c.startswith("ABILITY_") else 0.5)
            if ctx.mode == "harvest_and_closeout" and c in ("FLAG", "SHOOT", "QUICK_SHOT"):
                urgency += 0.35
            if ctx.mode == "stabilize_and_reposition" and c in ("WALK", "RUN", "DIVE", "STEP"):
                urgency += 0.3
            return (urgency * self.config["pass_decay_weight"], value, -unit_no, card)
        reserved = [item for item in chosen if item[2] in respawn_first]
        ordinary = [item for item in chosen if item[2] not in respawn_first]
        ordinary.sort(key=pass_priority, reverse=True)
        chosen = reserved + ordinary
        actions = [engine.PlannedAction(card=card, unit_number=unit_no)
                   for _, card, unit_no in chosen]
        # Grenade token is selected now and refreshed at execution by install().
        for action in actions:
            if action.card.upper() == "GRENADE":
                unit = game._unit(player, action.unit_number)
                if unit.alive and unit.position is not None and unit not in player.respawn_ready:
                    action.grenade_token = self.choose_grenade_token(game, player, unit)
        self.last_decision = {
            "phase": "PLANNING", "player": player.name, "round": ctx.round_no,
            "mode": ctx.mode, "energy": player.energy,
            "energy_shadow_price": ctx.energy_shadow_price,
            "actions": [{"card": a.card, "unit": a.unit_number,
                         "grenade_token": a.grenade_token} for a in actions],
            "rationale": "Tempo-weighted action selection with horizon-aware energy and attrition stabilization."
        }
        return actions

    def submit_plan(self, game: Any, player: Any) -> List[Any]:
        actions = self.plan_actions(game, player)
        game.plan(player.name, actions)
        return actions

    def install(self, game: Any, player_names: Optional[Iterable[str]] = None) -> "VanguardTempo":
        """Attach live movement, target-ranking, and grenade selection to selected seats.

        When mixed with other AI profiles, non-Vanguard players continue to use
        the engine's original movement and target ordering unchanged.
        """
        key = id(game)
        if key in self._originals:
            return self
        self._originals[key] = {
            "_choose_move_path": game._choose_move_path,
            "_available_shoot_targets": game._available_shoot_targets,
            "_execute_action": game._execute_action,
        }
        agent = self
        selected_names = set(player_names) if player_names is not None else {
            p.name for p in game.players
        }

        def choose_move(this, player, unit, card):
            if player.name not in selected_names:
                return agent._originals[key]["_choose_move_path"](player, unit, card)
            return agent.choose_move_path(this, player, unit, card)

        def available_targets(this, player, unit, dice_rate, excluded=None):
            candidates = agent._originals[key]["_available_shoot_targets"](
                player, unit, dice_rate, excluded
            )
            if player.name not in selected_names:
                return candidates
            return agent._rank_shot_candidates(this, player, unit, candidates, dice_rate)

        def execute_action(this, player, action):
            if player.name in selected_names and action.card.upper() == "GRENADE":
                unit = this._unit(player, action.unit_number)
                if unit.alive and unit.position is not None and unit not in player.respawn_ready:
                    action.grenade_token = agent.choose_grenade_token(this, player, unit)
            return agent._originals[key]["_execute_action"](player, action)

        game._choose_move_path = MethodType(choose_move, game)
        game._available_shoot_targets = MethodType(available_targets, game)
        game._execute_action = MethodType(execute_action, game)
        return self

    def uninstall(self, game: Any) -> None:
        originals = self._originals.pop(id(game), None)
        if not originals:
            return
        game._choose_move_path = originals["_choose_move_path"]
        game._available_shoot_targets = originals["_available_shoot_targets"]
        game._execute_action = originals["_execute_action"]


def choose_bid_for_player(game: Any, player: Any,
                          config: Optional[Dict[str, Any]] = None) -> Optional[Tuple[int, int]]:
    return VanguardTempo(config).choose_bid_for_player(game, player)

def plan_player(game: Any, player: Any,
                config: Optional[Dict[str, Any]] = None) -> List[Any]:
    return VanguardTempo(config).submit_plan(game, player)
