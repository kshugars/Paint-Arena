"""Paint Arena Hard AI v3: search and a trained position evaluator.

Decisions
  bidding    plans the round once for every slot's cards, then picks the slot
             whose best plan is worth most after paying the cheapest legal bid.
  planning   searches card/unit/order assignments; each candidate is played out
             against several sampled opponent plans (shared dice) and scored.
  execution  when a card is revealed, chooses the destination, target, grenade
             hex or respawn space by trying each option in further play-outs.

Execution choices are the same ones the rules give a human player. The agent
reads only public information: board, tracks, won bid cards, and the actions
opponents have already revealed. It never reads opponents' unrevealed plans,
the deck order or the game's random generator, and it never changes game state
(apart from filling in its own PlannedAction before it resolves).
"""
from __future__ import annotations

import math
import os
import random
import time
import traceback
import zlib

import paint_arena_engine_v19 as engine
import paint_arena_hard_brain as B
import paint_arena_hard_core as C

sim = engine.sim

AGENT_VERSION = "3.1"

BASE_DECK = tuple(C.CARD_ID[c] for c in sorted(sim.PLAYER_ACTION_DECK.elements()))

# Search effort. Iteration counts are deterministic; the second limits are only
# a safety net for slow hosts. PA_AI_EFFORT scales everything (default 1.0).
SETTINGS = {
    "plan_iterations": 420,
    "plan_scenarios": 6,
    "plan_seconds": 2.5,
    "bid_iterations": 45,
    "bid_scenarios": 3,
    "bid_seconds": 2.5,
    "exec_scenarios": 40,
    "exec_options": 13,
    "exec_seconds": 1.2,
}

# Personalities adjust what the agent wants, not what it is allowed to do.
STYLES = {
    "normal": {},
    "rusher": {"policy": {"kill": 1.45, "risk": 0.65, "move_shot": 1.3, "shot": 1.4},
               "kill_bonus": 2.2, "card_bonus": {"SHOOT": 0.8, "QUICK_SHOT": 1.6,
                                                 "MOVE_AND_SHOOT": 1.2}},
    "turtle": {"policy": {"risk": 1.9, "unit": 1.4, "now": 1.12,
                          "near_next": 1.30, "next": 1.18, "next2": 1.35},
               "loss_penalty": 3.2},
    "banker": {"energy_bonus": 0.22, "bid_tax": 0.45},
    "zone_holder": {"policy": {"now": 1.28, "near": 1.42, "next": 1.45,
                               "near_next": 1.35, "next2": 1.40, "kill": 0.85},
                    "cell_bonus": 1.5, "card_bonus": {"FLAG": 1.5}},
    "demolitionist": {"policy": {"ff": 0.65, "kill": 1.22,
                                 "kill_cell": 1.20, "kill_ability": 1.15},
                      "grenade_bonus": 7.0,
                      "card_bonus": {"GRENADE": 9.0}},
}


def _style_policy(style):
    policy = dict(B.POLICY)
    for key, mult in STYLES[style].get("policy", {}).items():
        policy[key] = policy[key] * mult
    return policy


def _seed(*parts):
    return zlib.crc32(repr(parts).encode())


def _stable_player_key(player):
    """Identity for deterministic AI behavior; never depends on player-list index."""
    return str(getattr(player, "color", None) or player.name).strip().casefold()


def _stable_game_signature(game):
    """Canonical public game state, ordered by player identity rather than list position."""
    rows = []
    for player in sorted(game.players, key=_stable_player_key):
        units = []
        ready = getattr(player, "respawn_ready", ())
        for unit in sorted(player.units, key=lambda item: item.number):
            position = unit.position
            if position is None:
                position_key = None
            else:
                try:
                    position_key = tuple(position)
                except TypeError:
                    position_key = (getattr(position, "q", None),
                                    getattr(position, "r", None))
            units.append((int(unit.number), bool(unit.alive), position_key,
                          str(getattr(unit, "ability", None)), unit in ready))
        rows.append((
            _stable_player_key(player),
            int(player.energy), int(player.kill_track), int(player.respawn_track),
            int(player.ability_track), int(player.points), tuple(units),
            tuple(sorted(str(card) for card in game.bid_cards.get(player.name, ()))),
        ))
    first = game.players[game.first_player_index]
    slots = tuple(
        (int(slot.number),
         _stable_player_key(game.by_name[slot.bidder]) if slot.bidder else None,
         slot.bid_value, tuple(slot.cards))
        for slot in sorted(game.bid_slots.values(), key=lambda item: item.number)
    )
    return (int(game.round_index), _stable_player_key(first), tuple(rows), slots)


def _stable_progress_signature(game):
    """Only revealed actions are included; unrevealed opponent plans stay hidden."""
    rows = []
    for player in sorted(game.players, key=_stable_player_key):
        cursor = game.action_cursor.get(player.name, 0)
        revealed = tuple(
            (str(action.card).upper(), int(action.unit_number))
            for action in game.plans.get(player.name, ())[:cursor]
        )
        rows.append((_stable_player_key(player), int(cursor), revealed))
    return tuple(rows)


def _stable_unit_key(ctx, unit_index):
    player_index = ctx.owner[unit_index]
    return (str(ctx.colors[player_index]).casefold(),
            unit_index % ctx.upp + 1)


class _Scenario:
    """One guess at what the opponents will do, plus the dice used with it."""

    __slots__ = ("queues", "dice")

    def __init__(self, queues, dice):
        self.queues = queues
        self.dice = dice


class _Position:
    """A round-level view of the game from one player's side."""

    def __init__(self, agent, game, player):
        self.agent = agent
        self.game = game
        self.ctx = ctx = C.ctx_from_game(game)
        self.me = game.players.index(player)
        self.player_keys = tuple(_stable_player_key(p) for p in game.players)
        self.player_key = self.player_keys[self.me]
        self.stable_order = tuple(sorted(range(ctx.np), key=lambda i: self.player_keys[i]))
        self.rnd = game.round_index + 1
        self.state = C.state_from_game(game, ctx)
        self.first_next = game.players.index(game.bidding_order()[1])
        self.bid_cards = [[C.CARD_ID[c.upper()] for c in game.bid_cards.get(p.name, [])]
                          for p in game.players]
        self.tables = {}

    def opponent_table(self, agent, info, p, pool):
        """Memoised card usefulness for an opponent holding `pool`."""
        key = (p, tuple(sorted(pool)))
        table = self.tables.get(key)
        if table is None:
            table = self.tables[key] = agent._card_values(self, self.state, info, p, pool)
        return table

    def pool_without(self, p, played):
        pool = list(BASE_DECK) + list(self.bid_cards[p])
        for card in played:
            if card in pool:
                pool.remove(card)
        return pool


class HardAgent:
    def __init__(self, personality="normal", value=None, settings=None):
        key = str(personality).lower().replace("-", "_").replace(" ", "_")
        if key.startswith("ledger_"):
            key = key[len("ledger_"):]
        if key not in STYLES:
            key = "normal"
        self.personality = key
        self.style = STYLES[key]
        self.policy = _style_policy(key)
        self.value = value if value is not None else default_value()
        self.settings = dict(SETTINGS)
        if settings:
            self.settings.update(settings)
        try:
            effort = float(os.environ.get("PA_AI_EFFORT", "1") or 1)
        except ValueError:
            effort = 1.0
        effort = max(0.05, min(effort, 10.0))
        if effort != 1.0:
            for name in ("plan_iterations", "bid_iterations", "exec_scenarios"):
                self.settings[name] = max(2, int(round(self.settings[name] * effort)))
            for name in ("plan_seconds", "bid_seconds", "exec_seconds"):
                self.settings[name] *= max(effort, 0.25)
        self.last_diagnostics = {}
        self._bid_cache = {}
        self._exec_cache = {}
        self._goal_cache_key = None
        self._goal_cache_value = None
        self._movement_cache_key = None
        self._movement_history = {}

    # ------------------------------------------------------------------
    # shared pieces
    # ------------------------------------------------------------------
    def _info(self, pos, pools):
        ctx = pos.ctx
        fraction = []
        for pool in pools:
            if not pool:
                fraction.append(0.0)
                continue
            shots = sum(1.0 for c in pool if C.IS_SHOOT[c])
            shots += sum(0.5 for c in pool if c == C.GRENADE)
            fraction.append(shots / len(pool))
        policies = [self.policy if p == pos.me else B.POLICY for p in range(ctx.np)]
        info = B.RoundInfo(ctx, pos.rnd, fraction, policies)

        # Freeze this agent's team's scoring destinations for the round. The
        # cache survives fresh execution-planning contexts after each action,
        # eliminating goal churn between consecutive decisions.
        cache_key = (id(pos.game), pos.rnd, pos.me)
        if cache_key != self._goal_cache_key:
            self._goal_cache_key = cache_key
            self._goal_cache_value = B._team_scoring_goals(ctx, pos.state, info, pos.me)
        info.team_goals[pos.me] = self._goal_cache_value

        # Keep a short per-unit movement history across the separate contexts
        # created for each live action in this round.
        movement_key = (id(pos.game), pos.rnd, pos.me)
        if movement_key != self._movement_cache_key:
            self._movement_cache_key = movement_key
            self._movement_history = {}
        info.recent_positions = self._movement_history
        return info

    def _score(self, pos, end, start):
        """Value of an end-of-round state (scores the round first)."""
        ctx = pos.ctx
        me = pos.me
        C.score_round(ctx, end, pos.rnd)
        value = self.value.evaluate(ctx, end, pos.rnd, me, pos.first_next)
        style = self.style
        if style:
            if "kill_bonus" in style:
                value += style["kill_bonus"] * (end.kill[me] - start.kill[me])
            if "grenade_bonus" in style:
                value += style["grenade_bonus"] * end.gk[me]
            if "loss_penalty" in style:
                value -= style["loss_penalty"] * (start.resp[me] - end.resp[me])
            if "energy_bonus" in style:
                value += style["energy_bonus"] * end.energy[me]
            if "cell_bonus" in style and pos.rnd < 8:
                nxt = ctx.sched[pos.rnd + 1]
                color = ctx.cb.color
                value += style["cell_bonus"] * sum(
                    1 for u in ctx.units[me]
                    if end.pos[u] >= 0 and color[end.pos[u]] >= 0
                    and (nxt[color[end.pos[u]]] or ctx.sched[pos.rnd][color[end.pos[u]]]))
        return value

    # ------------------------------------------------------------------
    # sampling plans
    # ------------------------------------------------------------------
    def _card_values(self, pos, state, info, p, pool):
        """Rough (card, unit) usefulness from the current position."""
        ctx = pos.ctx
        cb = ctx.cb
        units = ctx.units[p]
        lefts = [ctx.action_count] * ctx.np
        table = {}
        sched = ctx.sched[pos.rnd]
        press = B.press_now(info, ctx, lefts, p)
        # Value movement as a setup for a later shot as well as for its
        # immediate destination. Full round simulations decide the trade-off.
        has_shot_followup = any(c in pool for c in (C.SHOOT, C.QUICK_SHOT))
        move_cards = [c for c in set(pool)
                      if c in (C.RUN, C.STEP, C.WALK, C.DIVE)]
        has_move_followup = bool(move_cards)
        for u in units:
            here = None
            shot1 = shot2 = None
            if state.st[u] == C.ON_BOARD:
                start = state.pos[u]
                occ = state.occ & ~(1 << start)
                here = B.cell_score(ctx, state, info, u, start, press, state.occ,
                                    info.policies[p], False, False)
            for card in set(pool):
                if state.st[u] != C.ON_BOARD:
                    if state.st[u] == C.READY:
                        table[card, u] = 3.5
                    else:
                        table[card, u] = -5.0
                    continue
                if C.IS_MOVE[card]:
                    ranked = B.ranked_destinations(ctx, state, info, u, card, lefts,
                                                   has_shot_followup and card != C.SHOOT_MOVE)
                    v = ranked[0][0] - here + 0.6
                    if card == C.SHOOT_MOVE:
                        if shot2 is None:
                            shot2 = B.best_shot_from(ctx, state, info, u, start, occ, 2,
                                                     info.policies[p])
                        v += shot2
                    if card == C.STEP:
                        v += 0.3
                elif card == C.SHOOT:
                    if shot1 is None:
                        shot1 = B.best_shot_from(ctx, state, info, u, start, occ, 1,
                                                 info.policies[p])
                    v = shot1 + 0.2
                    # Encourage the search to consider moving into a firing
                    # lane before spending a later Shoot card.
                    if has_move_followup:
                        setup = 0.0
                        for move_card in move_cards:
                            for dest in C.move_options(ctx, state, u, move_card):
                                if dest == start:
                                    continue
                                setup = max(setup, B.best_shot_from(
                                    ctx, state, info, u, dest, occ | (1 << dest),
                                    1, info.policies[p]))
                        # Make a same-unit move-then-shoot combination
                        # competitive with shooting from the current cell.
                        v += 0.90 * setup
                elif card == C.QUICK_SHOT:
                    if shot2 is None:
                        shot2 = B.best_shot_from(ctx, state, info, u, start, occ, 2,
                                                 info.policies[p])
                    v = 1.3 * shot2 + 0.2
                elif card == C.REST:
                    v = 1.1 if state.energy[p] < 29 else 0.1
                elif card == C.THINK:
                    v = 1.7 if state.energy[p] < 27 else 0.2
                elif card == C.FLAG:
                    v = 2.6
                elif card == C.GRENADE:
                    v = B.ranked_tokens(ctx, state, info, u, 1)[0][0]
                else:
                    v = 2.0 if not state.ab[u] else -0.5
                if state.ab[u] == C.SMART and card in (C.REST, C.THINK):
                    v += 0.5
                table[card, u] = v
        return table

    def _sample_plan(self, pos, state, table, p, pool, count, used, rng, noise):
        """Draw `count` (card, unit) actions for player p from `pool`."""
        ctx = pos.ctx
        units = ctx.units[p]
        options = []
        for i, card in enumerate(pool):
            for u in units:
                gumbel = -math.log(-math.log(rng.random() * 0.999998 + 0.000001))
                options.append((table[card, u] + noise * gumbel, i, card,
                                _stable_unit_key(ctx, u), u))
        options.sort(key=lambda row: (-row[0], row[1], row[2], row[3]))
        taken = set()
        per = dict(used)
        chosen = []
        for _, i, card, _, u in options:
            if len(chosen) >= count:
                break
            if i in taken or per.get(u, 0) >= 2:
                continue
            taken.add(i)
            per[u] = per.get(u, 0) + 1
            chosen.append((card, u))
        # Plausible ordering: abilities and ready shots early, moves onto
        # scoring ground late, energy anywhere.
        keyed = []
        moving_units = {
            u for card, u in chosen
            if card in (C.RUN, C.STEP, C.WALK, C.DIVE)
        }
        shooting_units = {
            u for card, u in chosen
            if card in (C.SHOOT, C.QUICK_SHOT)
        }
        for card, u in chosen:
            # A real legal shot now takes priority; otherwise, if this unit
            # has both a move and a shot, move it into a firing lane first.
            legal_shot_now = False
            if card in (C.SHOOT, C.QUICK_SHOT) and state.st[u] == C.ON_BOARD:
                rate = 2 if card == C.QUICK_SHOT else 1
                legal_shot_now = bool(C.shot_targets(ctx, state, u, rate))
            if card >= C.AB_ACC:
                key = 0.2
            elif card in (C.SHOOT, C.QUICK_SHOT, C.GRENADE):
                key = 0.4 if table[card, u] > 1.0 else 0.8
            elif C.IS_MOVE[card]:
                key = 0.55
            else:
                key = 0.5

            if card in (C.SHOOT, C.QUICK_SHOT) and u in moving_units:
                key = -0.35 if legal_shot_now else 1.10
            elif card in (C.RUN, C.STEP, C.WALK, C.DIVE) and u in shooting_units:
                key = 0.10
            elif legal_shot_now:
                # A currently available shot can disappear before this player
                # acts again, so use the legal target test rather than distance.
                key = -0.35
            keyed.append((key + rng.random() * 0.7, _stable_unit_key(ctx, u), card, u))
        keyed.sort(key=lambda row: (row[0], row[1], row[2]))
        return [(card, u) for _, _, card, u in keyed]

    def _scenarios(self, pos, info, count, rng, tag):
        """Sample complete opponent plans for a round that has not started."""
        ctx = pos.ctx
        state = pos.state
        tables = {}
        for p in pos.stable_order:
            if p != pos.me:
                pool = pos.pool_without(p, ())
                tables[p] = (pool, pos.opponent_table(self, info, p, pool))
        out = []
        for k in range(count):
            queues = [None] * ctx.np
            for p, (pool, table) in tables.items():
                noise = (0.35, 0.8, 0.6, 1.4, 0.5, 1.0)[k % 6]
                plan = self._sample_plan(pos, state, table, p, pool, ctx.action_count, {}, rng, noise)
                queues[p] = B.make_queue(plan)
            out.append(_Scenario(queues, B.make_dice(rng)))
        return out

    # ------------------------------------------------------------------
    # plan search
    # ------------------------------------------------------------------
    def _play(self, pos, info, order, plan, scenario, state):
        queues = list(scenario.queues)
        queues[pos.me] = B.make_queue(plan)
        end = state.copy()
        B.simulate(pos.ctx, end, info, order, queues, [0] * pos.ctx.np, scenario.dice)
        return self._score(pos, end, state)

    def _search(self, pos, order, pool, iterations, scenarios, seconds, rng, state=None,
                warm=None):
        """Return (mean value, plan) of the best plan found for `pool`."""
        ctx = pos.ctx
        state = state if state is not None else pos.state
        me = pos.me
        units = ctx.units[me]
        k = ctx.action_count
        pools = [pos.pool_without(p, ()) for p in range(ctx.np)]
        pools[me] = list(pool)
        info = self._info(pos, pools)
        scen = self._scenarios(pos, info, scenarios, random.Random(_seed("sc", rng.random())), "plan")
        table = self._card_values(pos, state, info, me, pool)
        deadline = time.perf_counter() + seconds
        evaluations = [0]

        def full(plan, against):
            total = []
            for sc in against:
                total.append(self._play(pos, info, order, plan, sc, state))
            evaluations[0] += 1
            return total

        seeds = []
        if warm:
            seeds.append(warm)
        for noise in (0.0, 0.25, 0.6, 1.2):
            seeds.append(self._sample_plan(pos, state, table, me, pool, k, {}, rng, noise))
        scored = []
        for plan in seeds:
            values = full(plan, scen)
            scored.append((sum(values) / len(values), plan, values))
        scored.sort(key=lambda x: -x[0])
        best_mean, best, best_values = scored[0]
        current, current_values = best, best_values
        elite = {tuple(best): best_mean}
        seen = {tuple(plan) for _, plan, _ in scored}
        since = 0
        it = 0
        limit = max(iterations, len(seeds))
        while it < limit:
            it += 1
            if it % 8 == 0 and time.perf_counter() > deadline:
                break
            cand = self._mutate(current, pool, units, rng)
            if rng.random() < 0.3:
                cand = self._mutate(cand, pool, units, rng)
            key = tuple(cand)
            if key in seen:
                continue
            seen.add(key)
            # paired comparison on the same scenarios, abandoned early if poor
            values = []
            diff = 0.0
            rejected = False
            for j, sc in enumerate(scen):
                v = self._play(pos, info, order, cand, sc, state)
                values.append(v)
                diff += v - current_values[j]
                if j >= 1 and j < len(scen) - 1 and diff / (j + 1) < -4.0:
                    rejected = True
                    break
            evaluations[0] += 1
            if not rejected:
                mean = sum(values) / len(values)
                if diff >= 0:
                    current, current_values = cand, values
                if mean > best_mean:
                    best_mean, best, best_values = mean, cand, values
                    since = 0
                if mean > best_mean - 3.0:
                    elite[key] = mean
            since += 1
            if since > max(60, iterations // 4):
                since = 0
                current, current_values = best, best_values
                current = self._mutate(self._mutate(self._mutate(best, pool, units, rng),
                                                    pool, units, rng), pool, units, rng)
                current_values = full(current, scen)
        return best_mean, best, elite, info, evaluations[0]

    @staticmethod
    def _mutate(plan, pool, units, rng):
        k = len(plan)
        for _ in range(12):
            cand = list(plan)
            m = rng.random()
            i = rng.randrange(k)
            if m < 0.30:
                cand[i] = (cand[i][0], rng.choice(units))
            elif m < 0.48:
                j = rng.randrange(k)
                cand[i], cand[j] = cand[j], cand[i]
            elif m < 0.62:
                j = rng.randrange(k)
                (ci, ui), (cj, uj) = cand[i], cand[j]
                cand[i], cand[j] = (ci, uj), (cj, ui)
            elif m < 0.80:
                unused = list(pool)
                for card, _ in cand:
                    unused.remove(card)
                if not unused:
                    continue
                cand[i] = (rng.choice(unused), cand[i][1])
            else:
                j = rng.randrange(k)
                item = cand.pop(i)
                cand.insert(j, item)
            per = {}
            legal = True
            for _, u in cand:
                per[u] = per.get(u, 0) + 1
                if per[u] > 2:
                    legal = False
                    break
            if legal and cand != plan:
                return cand
        return list(plan)

    # ------------------------------------------------------------------
    # bidding
    # ------------------------------------------------------------------
    def _slot_order(self, pos, slot_number):
        """Execution order if we hold `slot_number` (others fill the rest)."""
        game = pos.game
        n = pos.ctx.np
        order = [None] * n
        order[slot_number - 1] = pos.me
        placed = {pos.me}
        for slot in game.bid_slots.values():
            if slot.bidder is None or slot.number == slot_number:
                continue
            p = game.players.index(game.by_name[slot.bidder])
            if p not in placed:
                order[slot.number - 1] = p
                placed.add(p)
        rest = [p for p in range(n) if p not in placed]
        # Fill free slots using the engine's bidding order. In normal games this
        # is the first-player rotation; diagnostic runs can supply a stable
        # physical order without changing the Hard AI's slot prediction.
        priority = {game.players.index(candidate): rank
                    for rank, candidate in enumerate(game.bidding_order())}
        rest.sort(key=lambda p: priority[p])
        for i in range(n):
            if order[i] is None:
                order[i] = rest.pop(0)
        return order

    def choose_bid_for_player(self, game, player):
        if any(s.bidder == player.name for s in game.bid_slots.values()):
            return None
        started = time.perf_counter()
        energy = player.energy
        options = []
        for number in sorted(game.bid_slots):
            slot = game.bid_slots[number]
            floor = slot.bid_value if slot.bidder is not None else -1
            legal = [b for b in engine.BID_VALUES if floor < b <= energy]
            if legal:
                options.append((number, legal[0]))
        if not options:
            return None
        if len(options) == 1:
            return options[0]

        pos = _Position(self, game, player)
        ctx = pos.ctx
        signature = (id(game), game.round_index, player.name,
                     tuple((n, tuple(game.bid_slots[n].cards)) for n in sorted(game.bid_slots)))
        cache = self._bid_cache.get(signature)
        if cache is None:
            self._bid_cache.clear()
            cache = self._bid_cache[signature] = {}
        results = []
        per_slot = self.settings["bid_seconds"] / len(options)
        for number, bid in options:
            entry = cache.get(number)
            if entry is None:
                entry = cache[number] = self._value_slot(game, player, pos, number, per_slot)
            results.append((self._price(pos, entry, number, bid), bid, number))
        results.sort(key=lambda x: (-x[0], x[1], x[2]))
        score, bid, number = results[0]
        self.last_diagnostics = {
            "kind": "bid", "seconds": round(time.perf_counter() - started, 4),
            "slot": number, "bid": bid,
            "slot_values": {str(n): round(s, 2) for s, _, n in results},
        }
        return number, bid

    def _value_slot(self, game, player, pos, number, seconds):
        """Best plan we could make if we won slot `number`."""
        ctx = pos.ctx
        order = self._slot_order(pos, number)
        # Assume each opponent ends up with the cards of the seat they fill.
        assumed = []
        for p in range(ctx.np):
            slot = game.bid_slots[order.index(p) + 1]
            assumed.append([C.CARD_ID[c.upper()] for c in slot.cards])
        saved = pos.bid_cards
        pos.bid_cards = assumed
        try:
            pool = list(BASE_DECK) + assumed[pos.me]
            bid_cards_by_player = tuple(
                (pos.player_keys[p], tuple(sorted(pos.bid_cards[p])))
                for p in pos.stable_order
            )
            rng = random.Random(_seed(
                "bid", game.round_index, pos.player_key, _stable_game_signature(game),
                bid_cards_by_player,
                tuple((n, tuple(game.bid_slots[n].cards)) for n in sorted(game.bid_slots))
            ))
            _, plan, _, _, _ = self._search(pos, order, pool, self.settings["bid_iterations"],
                                            self.settings["bid_scenarios"], seconds, rng)
            pools = [pos.pool_without(p, ()) for p in range(ctx.np)]
            info = self._info(pos, pools)
            # identical scenario seeds for every slot: differences are not luck
            rng = random.Random(_seed(
                "price", game.round_index, pos.player_key, _stable_game_signature(game)
            ))
            count = max(8, self.settings["bid_scenarios"] * 3)
            scen = self._scenarios(pos, info, count, rng, "price")
        finally:
            pos.bid_cards = saved
        return plan, order, scen, info

    def _price(self, pos, entry, number, bid):
        """Value of the slot's best plan after paying `bid` energy."""
        plan, order, scen, info = entry
        state = pos.state.copy()
        state.energy[pos.me] -= bid
        total = sum(self._play(pos, info, order, plan, sc, state) for sc in scen) / len(scen)
        style = self.style
        for card in pos.game.bid_slots[number].cards:
            total += style.get("card_bonus", {}).get(card, 0.0)
        total -= style.get("bid_tax", 0.0) * bid
        return total

    # ------------------------------------------------------------------
    # planning
    # ------------------------------------------------------------------
    def plan_actions_for_player(self, game, player):
        started = time.perf_counter()
        pos = _Position(self, game, player)
        ctx = pos.ctx
        me = pos.me
        order = [game.players.index(p) for p in
                 sorted(game.players, key=lambda p: game._slot_for(p.name))]
        pool = pos.pool_without(me, ())
        bid_cards_by_player = tuple(
            (pos.player_keys[p], tuple(sorted(pos.bid_cards[p])))
            for p in pos.stable_order
        )
        rng = random.Random(_seed(
            "plan", self.personality, pos.rnd, pos.player_key,
            _stable_game_signature(game), sorted(pool), bid_cards_by_player
        ))
        mean, best, elite, info, evals = self._search(
            pos, order, pool, self.settings["plan_iterations"], self.settings["plan_scenarios"],
            self.settings["plan_seconds"], rng)
        # Re-rank the finalists on fresh scenarios so the winner is not merely
        # the plan that happened to suit the search scenarios.
        finalists = sorted(elite.items(), key=lambda kv: -kv[1])[:6]
        if len(finalists) > 1:
            scen = self._scenarios(pos, info, self.settings["plan_scenarios"] * 3,
                                   random.Random(rng.random()), "final")
            ranked = []
            for key, search_mean in finalists:
                plan = list(key)
                fresh = sum(self._play(pos, info, order, plan, sc, pos.state) for sc in scen) / len(scen)
                ranked.append((0.75 * fresh + 0.25 * search_mean, plan))
            ranked.sort(key=lambda x: -x[0])
            mean, best = ranked[0]
        # A ready unit's first assigned action is the respawn action: the
        # engine places the unit and consumes that card without executing it.
        # Keep the chosen respawn timing, but assign its card only after the
        # useful actions have been selected. This leaves the lowest-value
        # otherwise-unused card in the respawn slot instead of wasting Dive,
        # Quick Shot, or another card the plan could use elsewhere.
        ready_units = {u for u in ctx.units[me] if pos.state.st[u] == C.READY}
        respawn_indices = []
        seen_ready = set()
        for i, (card, u) in enumerate(best):
            if u in ready_units and u not in seen_ready:
                respawn_indices.append(i)
                seen_ready.add(u)
        respawn_cards = []
        if respawn_indices:
            best = list(best)
            respawn_set = set(respawn_indices)
            remaining_cards = list(pool)
            for i, (card, _) in enumerate(best):
                if i not in respawn_set:
                    remaining_cards.remove(card)
            value_table = self._card_values(pos, pos.state, info, me, pool)
            active_units = [u for u in ctx.units[me] if pos.state.st[u] == C.ON_BOARD]

            def respawn_card_value(card):
                if not active_units:
                    return 0.0
                return max(value_table.get((card, u), 0.0) for u in active_units)

            remaining_cards.sort(key=lambda card: (respawn_card_value(card), card))
            for i in respawn_indices:
                if remaining_cards:
                    assigned_card = remaining_cards.pop(0)
                    _, unit = best[i]
                    best[i] = (assigned_card, unit)
                    respawn_cards.append(C.CARD_NAMES[assigned_card])

        actions = []
        for card, u in best:
            action = engine.PlannedAction(C.CARD_NAMES[card], (u % ctx.upp) + 1)
            if card == C.GRENADE and pos.state.pos[u] >= 0:
                # A sensible hex is stored with the plan; the live choice made
                # when the card is revealed replaces it. Without one the engine
                # would default to the thrower's own hex.
                safe = B.safe_tokens(ctx, pos.state, info, u)
                if safe:
                    action.grenade_token = ctx.cb.cells[safe[0][1]]
            actions.append(action)
        self.last_diagnostics = {
            "kind": "plan", "seconds": round(time.perf_counter() - started, 4),
            "evaluations": evals, "value": round(mean, 3),
            "respawn_slots": len(respawn_indices),
            "respawn_cards": respawn_cards,
        }
        return actions

    # ------------------------------------------------------------------
    # execution
    # ------------------------------------------------------------------
    def _live(self, game, player, unit):
        """Position in the middle of execution, plus the public round context."""
        pos = _Position(self, game, player)
        ctx = pos.ctx
        me = pos.me
        order = [game.players.index(p) for p in game.execution_order]
        cursor = [game.action_cursor[p.name] for p in game.players]
        mine = game.plans[player.name]
        queue = [(C.CARD_ID[a.card.upper()], ctx.units[me][a.unit_number - 1]) for a in mine]
        current = cursor[me]
        card, uid = queue[current]
        cursor_after = list(cursor)
        cursor_after[me] = current + 1
        turn = (order.index(me) + 1) % len(order)
        # Only actions that have been revealed are read from other players.
        revealed = []
        pools = []
        for p, owner in enumerate(game.players):
            if p == me:
                revealed.append([])
                pools.append([c for c, _ in queue[current + 1:]])
                continue
            done = [(C.CARD_ID[a.card.upper()], ctx.units[p][a.unit_number - 1])
                    for a in game.plans[owner.name][:cursor[p]]]
            revealed.append(done)
            pools.append(pos.pool_without(p, [c for c, _ in done]))
        return pos, order, turn, queue, cursor, cursor_after, current, card, uid, revealed, pools

    def _rest_scenarios(self, pos, info, revealed, pools, cursor, count, rng):
        """Sample the opponents' still-hidden actions."""
        ctx = pos.ctx
        state = pos.state
        tables = {}
        for p in pos.stable_order:
            if p != pos.me and ctx.action_count - cursor[p] > 0:
                tables[p] = pos.opponent_table(self, info, p, pools[p])
        out = []
        for k in range(count):
            queues = [None] * ctx.np
            for p in pos.stable_order:
                if p == pos.me:
                    continue
                used = {}
                for _, u in revealed[p]:
                    used[u] = used.get(u, 0) + 1
                left = ctx.action_count - cursor[p]
                rest = []
                if left > 0:
                    noise = (0.35, 0.8, 0.6, 1.4, 0.5, 1.0, 0.25)[k % 7]
                    rest = self._sample_plan(pos, state, tables[p], p, pools[p], left, used, rng, noise)
                queues[p] = B.make_queue([(c, u) for c, u in revealed[p]] + rest)
            out.append(_Scenario(queues, B.make_dice(rng)))
        return out

    def _decide(self, game, player, unit, options, forced_card=None, priors=None):
        """Pick the option (cell or target unit) with the best average outcome."""
        if len(options) == 1:
            return options[0]
        started = time.perf_counter()
        pos, order, turn, queue, cursor, cursor_after, current, card, uid, revealed, pools = \
            self._live(game, player, unit)
        ctx = pos.ctx
        me = pos.me
        info = self._info(pos, pools)
        rng = random.Random(_seed(
            "exec", self.personality, pos.rnd, pos.player_key, current,
            _stable_game_signature(game), _stable_progress_signature(game)
        ))
        count = self.settings["exec_scenarios"]
        scenarios = self._rest_scenarios(pos, info, revealed, pools, cursor, count, rng)
        mine = B.make_queue(queue)
        later = mine[current][2]
        followup_card = mine[current][3]
        totals = [0.0] * len(options)
        alive = list(range(len(options)))
        lefts = [ctx.action_count - cursor_after[p] for p in range(ctx.np)]
        deadline = started + self.settings["exec_seconds"]
        done = 0
        for j, sc in enumerate(scenarios):
            queues = list(sc.queues)
            queues[me] = mine
            for i in alive:
                end = pos.state.copy()
                # a Shoot & Move destination is only chosen after its shot
                B.act(ctx, end, info, card, uid, lefts, later, sc.dice, current * 7 + 1,
                      choice=options[i], shot_done=True,
                      followup_card=followup_card)
                B.simulate(ctx, end, info, order, queues, cursor_after, sc.dice, turn)
                totals[i] += self._score(pos, end, pos.state)
            done = j + 1
            if done >= 4 and len(alive) > 3 and done % 3 == 1:
                ranked = sorted(alive, key=lambda i: -totals[i])
                cut = totals[ranked[0]] - 4.0 * done
                alive = [i for n, i in enumerate(ranked) if n < 3 or totals[i] > cut]
            if done >= 4 and time.perf_counter() > deadline:
                break
        scale = priors or {}
        best = max(alive, key=lambda i: (totals[i] / done + 0.12 * scale.get(options[i], 0.0), -i))
        self.last_diagnostics = {
            "kind": "execute", "seconds": round(time.perf_counter() - started, 4),
            "options": len(options), "scenarios": done,
        }
        return options[best]

    def choose_move_path(self, game, player, unit, card):
        card_id = C.CARD_ID.get(card.upper())
        if card_id is None or not C.IS_MOVE[card_id] or unit.position is None or not unit.alive:
            return []
        pos, order, turn, queue, cursor, cursor_after, current, _, uid, revealed, pools = \
            self._live(game, player, unit)
        ctx = pos.ctx
        info = self._info(pos, pools)
        lefts = [ctx.action_count - cursor_after[p] for p in range(ctx.np)]
        current_queue = B.make_queue(queue)
        later = current_queue[current][2]
        followup_card = current_queue[current][3]
        ranked = B.ranked_destinations(ctx, pos.state, info, uid, card_id, lefts,
                                       later, followup_card=followup_card)
        if not ranked:
            return []
        top = ranked[:self.settings["exec_options"]]
        options = [d for _, d in top]
        # always consider a few destinations the quick rule dislikes but that score now
        sched = ctx.sched[pos.rnd]
        extra = [d for _, d in ranked[len(top):]
                 if ctx.cb.color[d] >= 0 and sched[ctx.cb.color[d]]][:3]
        options += extra
        priors = {d: s for s, d in ranked}
        dest = self._decide(game, player, unit, options, priors=priors)
        path = C.move_path(ctx, pos.state, uid, card_id, dest)
        if path:
            history = self._movement_history.setdefault(uid, [])
            history.append(pos.state.pos[uid])
            history.extend(path)
            del history[:-5]
        return [ctx.cb.cells[i] for i in path]

    def choose_shot_target(self, game, player, unit, dice_rate, excluded=None):
        candidates = game._available_shoot_targets(player, unit, dice_rate, excluded)
        if not candidates:
            return None
        if len(candidates) == 1:
            return candidates[0][3].name, candidates[0][4].number
        pos, order, turn, queue, cursor, cursor_after, current, card, uid, revealed, pools = \
            self._live(game, player, unit)
        ctx = pos.ctx
        index = {p.name: i for i, p in enumerate(game.players)}
        lookup = {ctx.units[index[row[3].name]][row[4].number - 1]: row for row in candidates}
        info = self._info(pos, pools)
        ranked = [t for _, _, t in B.ranked_targets(ctx, pos.state, info, uid, dice_rate)
                  if t in lookup]
        if not ranked:
            row = candidates[0]
            return row[3].name, row[4].number
        best = self._decide_shot(game, player, unit, ranked[:8], dice_rate, excluded)
        row = lookup[best]
        return row[3].name, row[4].number

    def _decide_shot(self, game, player, unit, targets, dice_rate, excluded):
        """Compare shot targets; the shot is resolved first, then the rest."""
        started = time.perf_counter()
        pos, order, turn, queue, cursor, cursor_after, current, card, uid, revealed, pools = \
            self._live(game, player, unit)
        ctx = pos.ctx
        me = pos.me
        info = self._info(pos, pools)
        rng = random.Random(_seed(
            "shot", self.personality, pos.rnd, pos.player_key, current, dice_rate,
            _stable_game_signature(game), _stable_progress_signature(game)
        ))
        scenarios = self._rest_scenarios(pos, info, revealed, pools, cursor,
                                         self.settings["exec_scenarios"], rng)
        mine = B.make_queue(queue)
        later = mine[current][2]
        followup_card = mine[current][3]
        lefts = [ctx.action_count - cursor_after[p] for p in range(ctx.np)]
        second_shot = card == C.QUICK_SHOT and not excluded
        skip = -1
        if excluded:
            index = {p.name: i for i, p in enumerate(game.players)}
            for name, number in excluded:
                skip = ctx.units[index[name]][number - 1]
        totals = [0.0] * len(targets)
        deadline = started + self.settings["exec_seconds"]
        done = 0
        for j, sc in enumerate(scenarios):
            queues = list(sc.queues)
            queues[me] = mine
            for i, target in enumerate(targets):
                end = pos.state.copy()
                B.do_shot(ctx, end, info, uid, dice_rate, sc.dice, current * 7 + 1,
                          excluded=skip, forced=target)
                if second_shot:
                    B.do_shot(ctx, end, info, uid, 2, sc.dice, current * 7 + 6, excluded=target)
                if card == C.SHOOT_MOVE:
                    ranked = B.ranked_destinations(ctx, end, info, uid, card, lefts,
                                                   later, followup_card=followup_card)
                    if ranked and ranked[0][1] != end.pos[uid]:
                        C.place(end, uid, ranked[0][1])
                    C.move_energy(ctx, end, uid, card)
                B.simulate(ctx, end, info, order, queues, cursor_after, sc.dice, turn)
                totals[i] += self._score(pos, end, pos.state)
            done = j + 1
            if done >= 4 and time.perf_counter() > deadline:
                break
        best = max(range(len(targets)), key=lambda i: (totals[i], -i))
        self.last_diagnostics = {"kind": "shot", "seconds": round(time.perf_counter() - started, 4),
                                 "options": len(targets), "scenarios": done}
        return targets[best]

    def choose_grenade_token(self, game, player, unit):
        pos, order, turn, queue, cursor, cursor_after, current, card, uid, revealed, pools = \
            self._live(game, player, unit)
        ctx = pos.ctx
        info = self._info(pos, pools)
        ranked = B.safe_tokens(ctx, pos.state, info, uid)
        if not ranked:
            return None

        # Grenade placement is first and foremost a tactical hit-pattern
        # decision.  The live look-ahead may break ties between placements,
        # but must not replace a strictly better expected blast with one that
        # hits fewer/less valuable opponents or needlessly exposes teammates.
        # B.ranked_tokens scores each unit using its actual blast hit
        # probability, victim value, and the friendly-fire penalty; safe_tokens
        # has already removed placements that are strictly dominated per unit.
        best_value = ranked[0][0]
        tied = [
            token for value, token in ranked
            if best_value - value <= 1e-9
        ]
        options = tied[:self.settings["exec_options"]]
        if len(options) == 1:
            token = options[0]
        else:
            priors = {t: best_value for t in options}
            token = self._decide(game, player, unit, options, priors=priors)
        return ctx.cb.cells[token]

    def choose_respawn_space(self, game, player, unit):
        pos, order, turn, queue, cursor, cursor_after, current, card, uid, revealed, pools = \
            self._live(game, player, unit)
        ctx = pos.ctx
        info = self._info(pos, pools)
        lefts = [ctx.action_count - cursor_after[p] for p in range(ctx.np)]
        later = B.make_queue(queue)[current][2]
        ranked = B.ranked_spawns(ctx, pos.state, info, uid, lefts, later)
        if not ranked:
            return None
        priors = {d: s for s, d in ranked}
        dest = self._decide(game, player, unit, [d for _, d in ranked], priors=priors)
        return ctx.cb.cells[dest]


class GuardedAgent:
    """Production wrapper: an unexpected error costs one decision, not the game.

    The failure is printed with its traceback and counted in `fallbacks`
    (the regression tests require the count to stay zero).
    """

    fallbacks = 0

    def __init__(self, agent, backup):
        self.agent = agent
        self.backup = backup
        self.personality = agent.personality

    @property
    def last_diagnostics(self):
        return self.agent.last_diagnostics

    def _failed(self, where):
        GuardedAgent.fallbacks += 1
        print(f"[Paint Arena] HARD_AI_FALLBACK in {where}", flush=True)
        traceback.print_exc()

    def choose_bid_for_player(self, game, player):
        try:
            return self.agent.choose_bid_for_player(game, player)
        except Exception:
            self._failed("bidding")
            return self.backup.choose_bid_for_player(game, player)

    def plan_actions_for_player(self, game, player):
        try:
            return self.agent.plan_actions_for_player(game, player)
        except Exception:
            self._failed("planning")
            return self.backup.plan_actions_for_player(game, player)

    def _builtin(self, game, player, call):
        saved = game.execution_agents.pop(player.name, None)
        try:
            return call()
        finally:
            if saved is not None:
                game.execution_agents[player.name] = saved

    def choose_move_path(self, game, player, unit, card):
        try:
            return self.agent.choose_move_path(game, player, unit, card)
        except Exception:
            self._failed("movement")
            return self._builtin(game, player, lambda: engine.PaintArenaGame._choose_move_path(
                game, player, unit, card))

    def choose_shot_target(self, game, player, unit, dice_rate, excluded=None):
        try:
            return self.agent.choose_shot_target(game, player, unit, dice_rate, excluded)
        except Exception:
            self._failed("shooting")
            return None  # the engine then takes the best legal hit chance

    def choose_grenade_token(self, game, player, unit):
        try:
            return self.agent.choose_grenade_token(game, player, unit)
        except Exception:
            self._failed("grenade")
            # furthest hex in range: never a deliberate self-hit
            cells = [c for c in game.board.cells if game.board.can_place_grenade(unit.position, c)]
            friends = [u.position for u in player.living_units()]
            return max(sorted(cells), key=lambda c: min(sim.hex_distance(c, f) for f in friends))

    def choose_respawn_space(self, game, player, unit):
        try:
            return self.agent.choose_respawn_space(game, player, unit)
        except Exception:
            self._failed("respawn")
            return None  # the engine then takes the first free starting hex


_VALUE = None


def default_value():
    global _VALUE
    if _VALUE is None:
        _VALUE = B.Value()
    return _VALUE


def attach(game, agents):
    """Give these seats live execution choices: {player name: HardAgent}."""
    game.execution_agents = dict(agents)
