"""Look-ahead policy, round simulation and position evaluation for the Hard AI.

Three pieces, all operating on the compact model in paint_arena_hard_core:

* a fast choice rule (destination / shot target / grenade hex / respawn space)
  used by every player inside simulations;
* `simulate`, which plays out the rest of a round from any point;
* `Value`, a trained estimate of how many more points each player will collect
  after the end of a given round, combined into one "how good is this for me"
  number.

Information rule: the choice rule sees only public information about other
players (positions, tracks, how many actions they have left and how many of
their known cards can shoot). It never looks at an opponent's actual plan.
"""
from __future__ import annotations

import json
import math
import os

import paint_arena_hard_core as C
from paint_arena_hard_core import (ACCURACY, DEAD, DODGE, ON_BOARD, P_COVER,
                                   P_OPEN, READY, SNEAKY)

HERE = os.path.dirname(os.path.abspath(__file__))
WEIGHTS_FILE = os.path.join(HERE, "paint_arena_hard_weights.json")

# Choice-rule weights (tuned by self-play; see tools/tune_policy.py).
POLICY = {
    "now": 1.00,        # points this round if the unit is still there at scoring
    "next": 0.42,       # points next round for sitting on a next-round colour
    "next2": 0.20,
    "near": 0.55,       # closeness to a colour that scores this round
    "near_next": 0.30,  # closeness to a colour that scores next round
    "risk": 1.00,       # cost of being shot, per unit of expected loss
    "unit": 3.2,        # what a unit's life is worth besides its cell
    "shot": 0.55,       # value of standing where a later shot is available
    "move_shot": 1.00,  # value of the shot that immediately follows a move
    "fire_q": 0.45,     # chance an enemy shooting card is spent on a given unit
    "kill": 3.4,        # base value of eliminating an enemy unit
    "kill_cell": 1.0,   # extra per point the victim would have scored
    "kill_ability": 1.8,
    "ff": 1.25,         # aversion to hitting one's own units with a grenade
}

_NEAR = (0.0, 0.55, 0.28, 0.12, 0.05)


def near(d):
    return _NEAR[d] if d < 5 else 0.0


class RoundInfo:
    """Public facts about the current round that the choice rule needs."""

    def __init__(self, ctx, rnd, shot_fraction, policies=None):
        self.ctx = ctx
        self.rnd = rnd
        # shot_fraction[p] = share of p's unrevealed cards that can shoot.
        self.shot_fraction = shot_fraction
        self.policies = policies or [POLICY] * ctx.np
        # Stable per-round team assignments are supplied by HardAgent. Search
        # simulations share this mapping so hypothetical movement cannot cause
        # a unit to switch destinations from one branch to another.
        self.team_goals = {}
        # Actual movement decisions made earlier this round. HardAgent keeps
        # this short history across fresh execution contexts to prevent loops.
        self.recent_positions = {}
        q = POLICY["fire_q"]
        self.press = [[1.0 - (1.0 - q) ** (left * frac) for left in range(12)]
                      for frac in shot_fraction]


def exposure(ctx, s, u, cell, press, occ):
    """Probability that unit u, standing on `cell`, is still alive at round end."""
    cb = ctx.cb
    line = cb.line
    pos = s.pos
    ab = s.ab
    mine = ab[u]
    survive = 1.0
    owner = ctx.owner
    for e in ctx.enemies[owner[u]]:
        c = pos[e]
        if c < 0:
            continue
        ln = line[c][cell]
        if ln is None or ln[0] & occ:
            continue
        p = press[owner[e]]
        if p <= 0.0:
            continue
        cover = ln[2]
        if cover and mine == SNEAKY:
            continue
        dice = ln[1]
        if mine == DODGE and not cover:
            dice += 2
        if ab[e] == ACCURACY:
            dice -= 2
        if dice < 0:
            dice = 0
        survive *= 1.0 - p * (P_COVER[dice] if cover else P_OPEN[dice])
    return survive


def victim_value(ctx, s, info, t, weights):
    v = weights["kill"]
    c = s.pos[t]
    k = ctx.cb.color[c]
    if k >= 0:
        v += weights["kill_cell"] * ctx.sched[info.rnd][k]
    if s.ab[t]:
        v += weights["kill_ability"]
    o = ctx.owner[t]
    if ctx.np > 2 and s.pts[o] >= max(s.pts):
        v *= 1.2
    return v


def best_shot_from(ctx, s, info, u, cell, occ, rate, weights):
    """Expected victim value of the best shot available from `cell`."""
    cb = ctx.cb
    row = cb.line[cell]
    pos = s.pos
    ab = s.ab
    acc = 2 if ab[u] == ACCURACY else 0
    best = 0.0
    for t in ctx.enemies[ctx.owner[u]]:
        c = pos[t]
        if c < 0:
            continue
        ln = row[c]
        if ln is None or ln[0] & occ:
            continue
        cover = ln[2]
        a = ab[t]
        if cover and a == SNEAKY:
            continue
        dice = ln[1] * rate - acc
        if a == DODGE and not cover:
            dice += 2
        if dice < 0:
            dice = 0
        ev = (P_COVER[dice] if cover else P_OPEN[dice]) * victim_value(ctx, s, info, t, weights)
        if ev > best:
            best = ev
    return best


def _cell_tables(ctx, rnd, weights):
    """Per-cell parts of the move score that do not depend on other units."""
    key = (rnd, weights["now"], weights["next"], weights["next2"], weights["near"],
           weights["near_next"])
    table = ctx.cache.get(key)
    if table is None:
        cb = ctx.cb
        now = ctx.sched[rnd]
        nxt = ctx.sched[rnd + 1]
        after = ctx.sched[rnd + 2]
        live, keep, flat = [], [], []
        for cell in range(cb.n):
            k = cb.color[cell]
            best_now = best_next = best_next2 = 0.0
            for colour in range(3):
                d = cb.cdist[colour][cell]
                if d < 5:
                    best_now = max(best_now, now[colour] * _NEAR[d])
                    if d:
                        best_next = max(best_next, nxt[colour] * _NEAR[d])
                        best_next2 = max(best_next2, after[colour] * _NEAR[d])
            base = (weights["near"] * best_now
                    + weights["near_next"] * best_next
                    + weights["next2"] * best_next2)
            here = keep_value = 0.0
            if k >= 0:
                here = weights["now"] * now[k]
                keep_value = weights["next"] * nxt[k]
                base += weights["next2"] * after[k] + 0.4 * keep_value
            # tiny deterministic preference for advancing towards the middle
            base -= 0.0001 * cb.cdist[0][cell]
            live.append(here + 0.6 * keep_value)
            flat.append(base)
        table = ctx.cache[key] = (live, flat)
    return table


def cell_score(ctx, s, info, u, cell, press, occ, weights, shoot_now, shoot_later):
    """How attractive `cell` is as the place where unit u ends this action."""
    live, flat = _cell_tables(ctx, info.rnd, weights)
    alive = exposure(ctx, s, u, cell, press, occ)
    worth = weights["unit"] + 2.0 if s.ab[u] else weights["unit"]
    value = flat[cell] + live[cell] * alive - weights["risk"] * (1.0 - alive) * worth
    if shoot_now:
        value += weights["move_shot"] * best_shot_from(ctx, s, info, u, cell, occ, 2, weights)
    elif shoot_later:
        value += weights["shot"] * best_shot_from(ctx, s, info, u, cell, occ, 1, weights)
    return value


def press_now(info, ctx, lefts, me):
    return [0.0 if p == me else info.press[p][lefts[p] if lefts[p] < 11 else 11]
            for p in range(ctx.np)]


def _team_scoring_goals(ctx, s, info, player):
    """Assign teammates distinct scoring cells using real walking distances.

    The first assignment for a round is retained in RoundInfo. This prevents
    replanning and hypothetical branches from repeatedly swapping destinations.
    """
    cached = info.team_goals.get(player)
    if cached is not None:
        return cached

    cb = ctx.cb
    rounds = (info.rnd, info.rnd + 1, info.rnd + 2)
    # Keep meaningful destinations in view beyond the immediate scoring
    # round, so units can prepare for the larger awards coming next.
    targets = []
    for cell, colour in enumerate(cb.color):
        if colour < 0:
            continue
        reward = sum(ctx.sched[r][colour] * weight
                     for r, weight in zip(rounds, (1.0, 0.75, 0.50))
                     if r < len(ctx.sched))
        if reward > 0:
            targets.append((cell, reward))
    units = [u for u in ctx.units[player] if s.pos[u] >= 0]
    goals = {}
    if not units or not targets:
        info.team_goals[player] = goals
        return goals

    # Minimum-cost one-to-one assignment. This avoids the locally attractive
    # but globally poor pairings that the previous greedy matcher could make.
    # Dummy columns let a unit remain unassigned if every real target is cut off.
    n = len(units)
    m = len(targets)
    columns = max(m, n)
    unreachable = 100000.0
    costs = []
    for unit in units:
        start = s.pos[unit]
        row = []
        for cell, reward in targets:
            distance = cb.wdist[start][cell]
            if distance >= 99:
                row.append(unreachable)
            else:
                row.append(distance - min(2.0, reward * 0.35) + cell * 0.00001)
        row.extend([50.0] * (columns - m))
        costs.append(row)

    # Hungarian algorithm for n <= columns, O(n^2 * columns).
    u_pot = [0.0] * (n + 1)
    v_pot = [0.0] * (columns + 1)
    matched = [0] * (columns + 1)
    way = [0] * (columns + 1)
    for i in range(1, n + 1):
        matched[0] = i
        j0 = 0
        minv = [float("inf")] * (columns + 1)
        used = [False] * (columns + 1)
        while True:
            used[j0] = True
            i0 = matched[j0]
            delta = float("inf")
            j1 = 0
            for j in range(1, columns + 1):
                if not used[j]:
                    cur = costs[i0 - 1][j - 1] - u_pot[i0] - v_pot[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(columns + 1):
                if used[j]:
                    u_pot[matched[j]] += delta
                    v_pot[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if matched[j0] == 0:
                break
        while True:
            j1 = way[j0]
            matched[j0] = matched[j1]
            j0 = j1
            if j0 == 0:
                break

    for j in range(1, columns + 1):
        i = matched[j]
        if i and j <= m and costs[i - 1][j - 1] < unreachable:
            goals[units[i - 1]] = targets[j - 1][0]

    info.team_goals[player] = goals
    return goals

def ranked_destinations(ctx, s, info, u, card, lefts, shoot_later, options=None,
                        followup_card=None):
    """All legal destinations for a move card, best first: [(score, cell)]."""
    cb = ctx.cb
    me = ctx.owner[u]
    weights = info.policies[me]
    press = press_now(info, ctx, lefts, me)
    start = s.pos[u]
    occ = s.occ & ~(1 << start)
    if options is None:
        options = C.move_options(ctx, s, u, card)
    shoot_now = card == C.MOVE_SHOOT
    live, flat = _cell_tables(ctx, info.rnd, weights)
    lose = weights["risk"] * (weights["unit"] + 2.0 if s.ab[u] else weights["unit"])
    goals = _team_scoring_goals(ctx, s, info, me)
    goal = goals.get(u)
    ranked = []
    for d in options:
        alive = exposure(ctx, s, u, d, press, occ | (1 << d))
        value = flat[d] + live[d] * alive - lose * (1.0 - alive)
        if shoot_now:
            value += weights["move_shot"] * best_shot_from(ctx, s, info, u, d, occ | (1 << d), 2, weights)
        elif shoot_later:
            value += weights["shot"] * best_shot_from(ctx, s, info, u, d, occ | (1 << d), 1, weights)
        # Reward progress toward this unit's distinct team-assigned scoring
        # cell. The assignment is shared by all teammates, not chosen in
        # isolation for each unit.
        # Penalize revisiting a cell this unit occupied earlier in the round.
        # This is deliberately softer than an absolute ban: a return can still
        # be correct when it scores, escapes danger, or is the only legal move.
        recent = info.recent_positions.get(u, ())
        if d != start and d in recent[:-1]:
            previous = max(i for i, cell in enumerate(recent[:-1]) if cell == d)
            age = len(recent) - 1 - previous
            value -= 2.4 if age <= 2 else 1.1

        if goal is not None:
            # Measure progress along the actual legal route, not straight-line
            # geometry. A small reversal cost reduces oscillation while still
            # allowing tactical detours for shots, survival, or scoring now.
            before = cb.wdist[start][goal]
            after = cb.wdist[d][goal]
            if before < 99 and after < 99:
                progress = before - after
                # Favor steady progress toward the unit's assigned scoring
                # lane. Tactical shot/survival value is still added separately,
                # so a genuine firing setup can justify a short detour.
                value += 1.35 * progress
                if progress < 0:
                    value -= 0.65 * (-progress)
                elif progress == 0 and d != start:
                    value -= 0.15
            else:
                value -= 2.5

            # Penalize a destination whose only shortest-route exits are
            # currently occupied by teammates. This catches narrow funnel
            # bottlenecks that a simple radius-based crowd penalty misses.
            if 0 < after < 99:
                next_steps = [n for n in cb.nb[d]
                              if cb.wdist[n][goal] == after - 1]
                if next_steps:
                    blocked = sum(
                        1 for n in next_steps
                        if s.at[n] >= 0 and s.at[n] != u
                        and ctx.owner[s.at[n]] == me
                    )
                    if blocked:
                        fraction = blocked / len(next_steps)
                        value -= 0.45 * fraction
                        if blocked == len(next_steps):
                            value -= 0.45

        # Discourage bottleneck crowding using walking distance, so a wall or
        # barrel cannot make two apparently distant teammates share a corridor.
        # Keep this modest: adjacency can still be tactically useful.
        crowd = 0.0
        for teammate in ctx.units[me]:
            if teammate == u or s.pos[teammate] < 0:
                continue
            distance = cb.wdist[d][s.pos[teammate]]
            if distance == 1:
                crowd += 0.22
            elif distance == 2:
                crowd += 0.08
        value -= crowd

        if followup_card is not None and C.IS_MOVE[followup_card]:
            # Look through this move to the same unit's next planned move. The
            # first square still matters (opponents may act before the follow-up),
            # but the second destination is the main positional objective.
            trial = s.copy()
            C.place(trial, u, d)
            C.move_energy(ctx, trial, u, card)
            follow_options = C.move_options(ctx, trial, u, followup_card)
            second = ranked_destinations(ctx, trial, info, u, followup_card,
                                         lefts, False, follow_options)
            if second:
                # Do not let the second move undo the first move's route.
                # For RUN/DIVE this also catches stepping back onto an
                # intermediate hex traversed by the first action.
                first_path = C.move_path(ctx, s, u, card, d)
                retraced = {start, *first_path[:-1]}
                second = [
                    (score - (2.4 if dest in retraced else 0.0), dest)
                    for score, dest in second
                ]
                second.sort(key=lambda row: (-row[0], row[1]))
                value = 0.35 * value + second[0][0]
        ranked.append((value, d))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    return ranked


def ranked_targets(ctx, s, info, u, rate, excluded=-1):
    """Legal shot targets best first: [(expected value, hit probability, unit)]."""
    weights = info.policies[ctx.owner[u]]
    out = [(p * victim_value(ctx, s, info, t, weights), p, t)
           for p, t in C.shot_targets(ctx, s, u, rate, excluded)]
    # Unit indices are assigned in player-list order; use owner identity and
    # unit number to make exact-value ties independent of that implementation detail.
    out.sort(key=lambda x: (-x[0], -x[1], ctx.unit_keys[x[2]]))
    return out


def ranked_tokens(ctx, s, info, u, limit=0):
    """Grenade landing cells best first: [(expected value, cell)]."""
    cb = ctx.cb
    me = ctx.owner[u]
    weights = info.policies[me]
    pos = s.pos
    living = []
    for t in range(ctx.nu):
        c = pos[t]
        if c < 0:
            continue
        if ctx.owner[t] != me:
            living.append((c, victim_value(ctx, s, info, t, weights)))
        else:
            k = cb.color[c]
            lost = weights["kill"] + (weights["kill_cell"] * ctx.sched[info.rnd][k] if k >= 0 else 0.0)
            if s.ab[t]:
                lost += weights["kill_ability"]
            living.append((c, -weights["ff"] * lost))
    rows = cb.gren_rows()
    totals = [0.0] * cb.n
    for c, v in living:
        totals = list(map(float.__add__, totals, map(float(v).__mul__, rows[c])))
    if limit == 1:  # hexes are in ascending order, so ties keep the first
        token = max(cb.tokens[pos[u]], key=totals.__getitem__)
        return [(totals[token], token)]
    out = [(totals[token], token) for token in cb.tokens[pos[u]]]
    out.sort(key=lambda x: (-x[0], x[1]))
    return out[:limit] if limit else out


def safe_tokens(ctx, s, info, u):
    """Grenade hexes worth considering, best first: [(expected value, cell)].

    A hex is discarded when another one is at least as safe for every unit of
    the thrower's side and at least as dangerous to every enemy (and differs),
    so a self-damaging throw survives only if it buys extra enemy damage.
    Hexes that would roll exactly the same dice are listed once.
    """
    me = ctx.owner[u]
    owner = ctx.owner
    pos = s.pos
    live = [t for t in range(ctx.nu) if pos[t] >= 0]
    rows = ctx.cb.gren_rows()
    out, vectors = [], []
    for value, token in ranked_tokens(ctx, s, info, u):
        # signed so that "larger is better" holds for every unit
        vec = tuple(-rows[pos[t]][token] if owner[t] == me else rows[pos[t]][token]
                    for t in live)
        out.append((value, token))
        vectors.append(vec)
    keep = []
    seen = set()
    for i, vec in enumerate(vectors):
        if vec in seen:
            continue
        seen.add(vec)
        dominated = any(other != vec and all(b >= a for a, b in zip(vec, other))
                        for other in vectors)
        if not dominated:
            keep.append(out[i])
    return keep


def ranked_spawns(ctx, s, info, u, lefts, shoot_later):
    me = ctx.owner[u]
    weights = info.policies[me]
    press = press_now(info, ctx, lefts, me)
    ranked = []
    for d in ctx.homes[me]:
        if (s.occ >> d) & 1:
            continue
        ranked.append((cell_score(ctx, s, info, u, d, press, s.occ | (1 << d), weights,
                                  False, shoot_later), d))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    return ranked


def spawn(s, u, cell):
    s.st[u] = ON_BOARD
    C.place(s, u, cell)


# --------------------------------------------------------------------------
# dice: one uniform number per (shooter, target, moment) gives common random
# numbers across the plans being compared.
# --------------------------------------------------------------------------
def make_dice(rng, size=1024):
    return rng.randbytes(size)


def do_shot(ctx, s, info, u, rate, dice, tick, excluded=-1, forced=None):
    """Fire one shot; returns the target unit (or -1 when nothing is legal)."""
    ranked = ranked_targets(ctx, s, info, u, rate, excluded)
    if not ranked:
        return -1
    choice = ranked[0]
    if forced is not None:
        for row in ranked:
            if row[2] == forced:
                choice = row
                break
    _, p, t = choice
    if dice[(u * 131 + t * 17 + tick) & 1023] < p * 256.0:
        C.kill(ctx, s, t, ctx.owner[u])
    return t


def do_grenade(ctx, s, token, u, dice, tick):
    for victim, p in C.blast(ctx, s, token):
        if dice[(u * 89 + victim * 23 + tick + 512) & 1023] < p * 256.0:
            me = ctx.owner[u]
            if ctx.owner[victim] != me:
                s.gk[me] += 1
            C.kill(ctx, s, victim, me)


def act(ctx, s, info, card, u, lefts, shoot_later, dice, tick, choice=None,
        shot_done=False, followup_card=None):
    """Resolve one action card. `choice` forces the player's live decision:
    a destination cell, a shot target unit, or a grenade cell. `shot_done`
    marks a Shoot & Move whose shot has already been resolved."""
    status = s.st[u]
    if status != ON_BOARD:
        if status == READY:
            if choice is None:
                ranked = ranked_spawns(ctx, s, info, u, lefts, shoot_later)
                if ranked:
                    spawn(s, u, ranked[0][1])
            elif not (s.occ >> choice) & 1:
                spawn(s, u, choice)
        return
    me = ctx.owner[u]
    if C.IS_MOVE[card]:
        if card == C.SHOOT_MOVE and not shot_done:
            if do_shot(ctx, s, info, u, 2, dice, tick) < 0:
                s.pts[me] -= 1.0  # movement still makes this a partially useful action
        dest = choice
        if dest is None:
            options = C.move_options(ctx, s, u, card)
            if len(options) > 1:
                dest = ranked_destinations(ctx, s, info, u, card, lefts, shoot_later,
                                            options, followup_card)[0][1]
            else:
                dest = options[0]
        if dest != s.pos[u]:
            C.place(s, u, dest)
        C.move_energy(ctx, s, u, card)
        if card == C.MOVE_SHOOT:
            if do_shot(ctx, s, info, u, 2, dice, tick) < 0:
                s.pts[me] -= 1.0  # movement still makes this a partially useful action
    elif card == C.SHOOT:
        if do_shot(ctx, s, info, u, 1, dice, tick, forced=choice) < 0:
            s.pts[me] -= 2.5  # the standalone shooting action was completely wasted
    elif card == C.QUICK_SHOT:
        first = do_shot(ctx, s, info, u, 2, dice, tick, forced=choice)
        if first >= 0:
            if do_shot(ctx, s, info, u, 2, dice, tick + 5, excluded=first) < 0:
                s.pts[me] -= 0.75  # only the second half of the card was wasted
        else:
            s.pts[me] -= 2.5
    elif card == C.REST:
        C.gain_energy(ctx, s, u, 3)
    elif card == C.THINK:
        C.gain_energy(ctx, s, u, 5)
    elif card == C.FLAG:
        s.pts[me] += 2
    elif card == C.GRENADE:
        token = choice
        if token is None:
            token = ranked_tokens(ctx, s, info, u, 1)[0][1]
        do_grenade(ctx, s, token, u, dice, tick)
    else:
        C.gain_ability(ctx, s, u, card - C.AB_ACC + 1)


def simulate(ctx, s, info, order, queues, start, dice, turn=0):
    """Play out the rest of a round in place.

    order  – player indices in execution order
    queues – queues[p] = [(card, unit, shoots_later), ...] for the whole round
    start  – start[p]  = number of p's actions already resolved
    turn   – position in `order` of the player who acts next
    """
    cursor = list(start)
    n = len(order)
    lefts = [len(queues[p]) - cursor[p] for p in range(ctx.np)]
    remaining = sum(lefts)
    k = turn
    while remaining > 0:
        p = order[k % n]
        k += 1
        i = cursor[p]
        q = queues[p]
        if i >= len(q):
            continue
        card, u, later, followup_card = q[i]
        cursor[p] = i + 1
        lefts[p] -= 1
        remaining -= 1
        act(ctx, s, info, card, u, lefts, later, dice, i * 7 + 1,
            followup_card=followup_card)
    return s


def make_queue(actions):
    """[(card, unit)] -> [(card, unit, unit_shoots_later, next_move_card)]."""
    out = []
    shooters = set()
    next_move = {}
    for card, u in reversed(actions):
        out.append((card, u, u in shooters, next_move.get(u)))
        if C.IS_SHOOT[card]:
            shooters.add(u)
        if C.IS_MOVE[card]:
            next_move[u] = card
    out.reverse()
    return out


# --------------------------------------------------------------------------
# position evaluation
# --------------------------------------------------------------------------
N_FEATURES = 40


def _feature_tables(ctx, rnd):
    """(points if on cell, closeness value, walking distance) for round `rnd`."""
    table = ctx.cache.get(("feat", rnd))
    if table is None:
        cb = ctx.cb
        sched = ctx.sched[rnd]
        on, close, far = [], [], []
        for cell in range(cb.n):
            k = cb.color[cell]
            here = sched[k] / 10.0 if k >= 0 else 0.0
            best = 0.0
            nearest = 9
            for colour in range(3):
                d = cb.cdist[colour][cell]
                if 0 < d < 5:
                    best = max(best, sched[colour] * _NEAR[d])
                if sched[colour] and d < nearest:
                    nearest = d
            on.append(here)
            close.append(0.0 if here else best / 10.0)
            far.append(nearest)
        table = ctx.cache[("feat", rnd)] = (on, close, far)
    return table


def features(ctx, s, rnd, first_next):
    """One feature vector per player, describing the position after round `rnd`
    has been scored. The pairwise threat picture is computed once and shared."""
    cb = ctx.cb
    pos = s.pos
    ab = s.ab
    owner = ctx.owner
    np_ = ctx.np
    nu = ctx.nu
    upp = float(ctx.upp)
    nopp = float(np_ - 1)
    occ = s.occ
    line = cb.line
    dist = cb.dist

    on = [[] for _ in range(np_)]
    live = []
    for u in range(nu):
        if pos[u] >= 0:
            on[owner[u]].append(u)
            live.append(u)

    # best hit chance against each unit, best hit chance each unit is offered,
    # and distance to the closest enemy
    threatened = [0.0] * nu
    threatened_by = [[0.0] * nu for _ in range(np_)]
    nearest_enemy = [99] * nu
    for shooter in live:
        o = owner[shooter]
        row = line[pos[shooter]]
        drow = dist[pos[shooter]]
        acc = 2 if ab[shooter] == ACCURACY else 0
        mine = threatened_by[o]
        for target in live:
            if owner[target] == o:
                continue
            c = pos[target]
            if drow[c] < nearest_enemy[target]:
                nearest_enemy[target] = drow[c]
            ln = row[c]
            if ln is None or ln[0] & occ:
                continue
            dice = ln[1]
            cover = ln[2]
            if cover and ab[target] == SNEAKY:
                continue
            if ab[target] == DODGE and not cover:
                dice += 2
            dice -= acc
            if dice < 0:
                dice = 0
            hit = P_COVER[dice] if cover else P_OPEN[dice]
            if hit > mine[target]:
                mine[target] = hit
                if hit > threatened[target]:
                    threatened[target] = hit

    ranks = [[0.0, 0.0, 0.0, 0.0] for _ in range(np_)]
    for r, awards in ctx.special.items():
        if r > rnd:
            for j, track in enumerate((s.energy, s.kill, s.resp, s.abt)):
                for q, got in enumerate(C.rank_points(track, awards)):
                    ranks[q][j] += got / 10.0

    abilities = [[0] * 7 for _ in range(np_)]
    for u in range(nu):
        if ab[u]:
            abilities[owner[u]][ab[u]] += 1

    r1 = ctx.sched[rnd + 1]
    r_sum = sum(r1) / 10.0
    on1, near1, far1 = _feature_tables(ctx, rnd + 1)
    on2, near2, _ = _feature_tables(ctx, rnd + 2)
    on3 = _feature_tables(ctx, rnd + 3)[0]

    # per-team sums of the positional terms
    team = []
    for q in range(np_):
        a = b = c_ = d_ = e_ = g = 0.0
        for u in on[q]:
            c = pos[u]
            a += on1[c]
            b += near1[c]
            c_ += on2[c]
            d_ += near2[c]
            e_ += on3[c]
            g += far1[c]
        team.append((a, b, c_, d_, e_, g))

    out = []
    energy, kills, resp, abt = s.energy, s.kill, s.resp, s.abt
    for p in range(np_):
        f = [0.0] * N_FEATURES
        others = [q for q in range(np_) if q != p]
        mine = on[p]
        n_on = len(mine)
        enemy_count = len(live) - n_on
        f[0] = 1.0
        f[1] = n_on / upp
        f[2] = (upp - n_on) / upp
        f[3] = enemy_count / (upp * nopp)
        e = energy[p]
        f[4] = e / 32.0
        f[5] = (e if e < 12 else 12) / 12.0
        best_e = max([energy[q] for q in others])
        f[6] = max(-16, min(16, e - best_e)) / 16.0
        f[7] = max(-5, min(5, kills[p] - max([kills[q] for q in others]))) / 5.0
        f[8] = max(-3, min(3, resp[p] - max([resp[q] for q in others]))) / 3.0
        f[9] = (abt[p] - max([abt[q] for q in others])) / 3.0
        f[10], f[11], f[12], f[13] = ranks[p]
        counts = abilities[p]
        n_ab = 0
        for k in range(1, 7):
            f[13 + k] = counts[k] / upp
            n_ab += counts[k]
        f[20] = sum([sum(abilities[q][1:]) for q in others]) / (upp * nopp)
        a, b, c_, d_, e_, g = team[p]
        f[21], f[22], f[23], f[24], f[25] = a, b, c_, d_, e_
        f[26] = sum([team[q][0] for q in others]) / nopp
        f[27] = sum([team[q][1] for q in others]) / nopp
        f[28] = sum([team[q][2] for q in others]) / nopp
        risk = exposed_value = 0.0
        enemy_dist = 0
        for u in mine:
            hit = threatened[u]
            risk += hit
            exposed_value += hit * on1[pos[u]]
            enemy_dist += nearest_enemy[u]
        f[29] = risk / upp
        f[31] = exposed_value
        offered = threatened_by[p]
        total = 0.0
        for t in live:
            total += offered[t]
        f[30] = total / (upp * nopp)
        f[32] = 1.0 if first_next == p else 0.0
        if mine:
            f[33] = g / n_on / 9.0
            f[34] = enemy_dist / n_on / 9.0 if enemy_count else 0.0
        f[35] = n_ab * (8 - rnd) / 20.0
        f[36] = (np_ - 2) / 4.0
        f[37] = a * (1.0 - f[29])
        f[38] = e * (8 - rnd) / 160.0
        f[39] = f[2] * r_sum
        out.append(f)
    return out


class Value:
    """Trained future-points model: one weight vector (or small net) per round."""

    def __init__(self, data=None):
        if data is None:
            data = self._load()
        self.data = data
        self.kind = data.get("kind", "bootstrap")
        self.sigma = data.get("sigma", [40, 36, 32, 28, 23, 18, 13, 8, 4])

    @staticmethod
    def _load():
        try:
            with open(WEIGHTS_FILE, encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return {"kind": "bootstrap"}

    def predict(self, rnd, f):
        """Expected additional points after round `rnd` for one feature vector."""
        if self.kind == "bootstrap":
            left = 8 - rnd
            return (10.0 * (f[10] + f[11] + f[12] + f[13]) * 0.6 + left * (2.0 * f[1] + 1.2 * f[5])
                    + 5.0 * f[21] + 3.0 * f[22] + 2.0 * f[23] + 1.0 * f[24] - 3.0 * f[29]
                    + 0.5 * left * sum(f[14:20]) * 2.5)
        if self.kind == "linear":
            return sum(map(float.__mul__, self.data["weights"][rnd - 1], f))
        # "mlp": shared two-layer net with the round as an extra input
        x = f[1:] + [(rnd - 4) / 4.0]
        mean, scale = self.data["mean"], self.data["scale"]
        x = [(a - m) * k for a, m, k in zip(x, mean, scale)]
        tanh = math.tanh
        hidden = [tanh(sum(map(float.__mul__, row, x)) + b)
                  for row, b in zip(self.data["w1"], self.data["b1"])]
        out = sum(map(float.__mul__, self.data["w2"], hidden)) + self.data["b2"]
        linear = sum(map(float.__mul__, self.data["skip"], x))
        return (out + linear) * self.data["y_scale"] + self.data["y_mean"]

    def future(self, ctx, s, rnd, first_next):
        """Predicted additional points for every player."""
        if rnd >= 8:
            return [0.0] * ctx.np
        return [self.predict(rnd, f) for f in features(ctx, s, rnd, first_next)]

    def evaluate(self, ctx, s, rnd, me, first_next, style=None):
        """Score an end-of-round position (already scored) from `me`'s side."""
        pts = s.pts
        totals = [a + b for a, b in zip(pts, self.future(ctx, s, rnd, first_next))]
        mine = totals[me]
        others = [totals[p] for p in range(ctx.np) if p != me]
        if len(others) == 1:
            rival = others[0]
        else:
            tau = 7.0
            top = max(others)
            rival = top + tau * math.log(sum(math.exp((x - top) / tau) for x in others) / len(others))
        lead = mine - rival
        sigma = self.sigma[min(rnd, len(self.sigma) - 1)]
        if rnd >= 8:
            # final position: winning matters most, margin breaks ties
            best = max(others)
            if pts[me] == best:
                tie_me = s.energy[me] + s.kill[me] + s.resp[me] + s.abt[me]
                tie_them = max(s.energy[p] + s.kill[p] + s.resp[p] + s.abt[p]
                               for p in range(ctx.np) if p != me and pts[p] == best)
                won = 1.0 if tie_me > tie_them else (0.5 if tie_me == tie_them else 0.0)
            else:
                won = 1.0 if pts[me] > best else 0.0
            return 0.35 * lead + 30.0 * (won - 0.5)
        return 0.6 * lead + 1.2 * sigma * math.tanh(lead / (1.6 * sigma))
