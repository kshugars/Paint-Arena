"""Paint Arena external agent: LEDGER.

Strategic identity: a checkpoint accountant. Every resource (energy, kills,
abilities, unit survival) is priced by its marginal special-track rank points
at the upcoming scoring checkpoints (rounds 4, 6, 8) against the opponents'
public track values. It buys cards at the cheapest legal printed bid, avoids
unnecessary exposure, and shoots/grenades only when expected value beats
retaliation risk.

Public API (see README): choose_bid_for_player, plan_actions_for_player,
get_agent_diagnostics, get_last_decision, configure.

The module only READS game state. It never mutates the engine, board, players
or the game's RNG; its own search uses a private, deterministic RNG.
"""
from __future__ import annotations

import time
import zlib
import random
from collections import Counter

import paint_arena_engine_v19 as engine

sim = engine.sim  # use the engine's own sim module so classes/rules match

AGENT_NAME = "Ledger"
AGENT_IDENTITY = ("Checkpoint accountant: prices every resource by marginal "
                  "special-track rank points and acts only when expected value "
                  "beats risk.")

CONFIG = {
    "seed": 0,               # mixed into the private search RNG
    "search_iterations": 240,
    "restarts": 3,
    "verbose": False,        # print one line per decision
    "keep_history": True,    # keep LAST_DECISION history (bounded)
    "history_limit": 64,
    "order_weight": 0.55,    # VP value of the earliest slot vs. the latest
}

LAST_DECISION: dict = {}
_HISTORY: list = []
_STATS = {"bids": 0, "plans": 0, "fallbacks": 0, "plan_seconds": 0.0,
          "last_error": None}

BID_VALUES = engine.BID_VALUES
CHECKPOINTS = engine.SPECIAL_AWARDS
ROUND_SCORING = engine.ROUND_SCORING
TRACKS = ("energy", "kill", "respawn", "ability")
RATE = {"energy": 0.0, "kill": 0.45, "respawn": -0.45, "ability": 0.30}
BOUNDS = {"energy": (0, 32), "kill": (0, 32), "respawn": (0, 32), "ability": (0, 5)}
EFFECT = {"ACCURACY": 0.30, "DODGE": 0.26, "FAST": 0.22,
          "SMART": 0.26, "SNEAKY": 0.24, "STAMINA": 0.26}
MOVE_STEPS = {"WALK": 1, "RUN": 2, "DIVE": 3, "STEP": 1,
              "MOVE_AND_SHOOT": 1, "SHOOT_AND_MOVE": 1}
SHOOT_CARDS = {"SHOOT", "QUICK_SHOT", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE"}
PTRY = 0.38           # chance an enemy with a line actually fires at a given unit
STALE = 0.78          # discount on positional expectations (others move first)
GRENADE_STALE = 0.70


# --------------------------------------------------------------------------
# configuration / diagnostics
# --------------------------------------------------------------------------
def configure(**kwargs):
    """Update module configuration (unknown keys raise KeyError)."""
    for k, v in kwargs.items():
        if k not in CONFIG:
            raise KeyError(k)
        CONFIG[k] = v
    return dict(CONFIG)


def _cfg(profile):
    cfg = dict(CONFIG)
    if isinstance(profile, dict):
        for k in CONFIG:
            if k in profile:
                cfg[k] = profile[k]
    return cfg


def get_agent_diagnostics():
    return {
        "name": AGENT_NAME,
        "identity": AGENT_IDENTITY,
        "config": dict(CONFIG),
        "stats": dict(_STATS),
        "modes": ["accrue", "contest", "guard", "scramble"],
        "notes": ("Planned paths/targets are advisory: the engine recomputes "
                  "movement and shot targets at execution time."),
    }


def get_last_decision():
    return dict(LAST_DECISION)


def get_decision_history():
    return list(_HISTORY)


def _record(entry, cfg):
    global LAST_DECISION
    LAST_DECISION = entry
    if cfg.get("keep_history"):
        _HISTORY.append(entry)
        del _HISTORY[:-int(cfg.get("history_limit", 64))]
    if cfg.get("verbose"):
        print("[Ledger]", entry.get("type"), entry.get("summary"))


# --------------------------------------------------------------------------
# ledger valuation (special-track rank points)
# --------------------------------------------------------------------------
def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _track_value(p, t):
    return {"energy": p.energy, "kill": p.kill_track,
            "respawn": p.respawn_track, "ability": p.ability_track}[t]


def _rank_points(me, opps, awards):
    greater = sum(1 for o in opps if o > me)
    tied = sum(1 for o in opps if o == me)
    pts = sum(awards[r] for r in range(greater, greater + tied + 1)
              if r < len(awards))
    return pts // (tied + 1)


def _expected_points(me, opps, awards, sigma):
    if sigma <= 0:
        return float(_rank_points(me, opps, awards))
    offs = (-1.0, -0.5, 0.0, 0.5, 1.0)
    return sum(_rank_points(me + o * sigma, opps, awards) for o in offs) / len(offs)


_SIGMA = {"energy": (2.5, 1.8), "kill": (0.6, 0.5),
          "respawn": (0.6, 0.5), "ability": (0.5, 0.35)}


def _checkpoint_value(game, player, track, my_value):
    r = game.round_index + 1
    lo, hi = BOUNDS[track]
    total = 0.0
    for c, awards in CHECKPOINTS.items():
        if c < r:
            continue
        dist = c - r
        w = 1.0 / (1 + (0.6 if track == "energy" else 0.35) * dist)
        proj = lambda v: _clamp(v + RATE[track] * dist, lo, hi)
        opps = [proj(_track_value(o, track)) for o in game.players if o is not player]
        s0, s1 = _SIGMA[track]
        total += w * _expected_points(proj(my_value), opps, awards, s0 + s1 * dist)
    return total


def _context(game, player):
    r = game.round_index + 1
    rounds_left = 8 - r + 1
    cv = lambda t, v: _checkpoint_value(game, player, t, v)
    e = player.energy
    ve = max((cv("energy", min(32, e + 4)) - cv("energy", e)) / 4.0,
             0.03 + 0.012 * (8 - r))
    if e > 24:  # near the cap, extra energy is partly wasted
        ve *= max(0.25, (32 - e) / 8.0)
    vk = max(cv("kill", min(32, player.kill_track + 1)) - cv("kill", player.kill_track), 0.15)
    vab = max(cv("ability", min(5, player.ability_track + 1)) - cv("ability", player.ability_track), 0.10)
    vr = max(cv("respawn", player.respawn_track) - cv("respawn", max(0, player.respawn_track - 1)), 0.10)
    others = [o.points for o in game.players if o is not player]
    lead = player.points - (max(others) if others else 0)
    if r >= 6 and lead <= -7:
        mode, aggr, riskw = "scramble", 1.35, 0.70
    elif r >= 5 and lead >= 6:
        mode, aggr, riskw = "guard", 0.85, 1.35
    elif r <= 3:
        mode, aggr, riskw = "accrue", 0.95, 1.10
    else:
        mode, aggr, riskw = "contest", 1.0, 1.0
    leader = None
    if others:
        best = max((o for o in game.players if o is not player), key=lambda o: o.points)
        leader = best.name
    return {"round": r, "rounds_left": rounds_left, "ve": ve, "vk": vk, "vab": vab,
            "vr": vr, "mode": mode, "aggr": aggr, "riskw": riskw, "lead": lead,
            "loss_base": vr + 1.35 + 0.4 * vk, "leader": leader}


def _ability_effect(ab, ctx):
    return EFFECT[ab] * min(ctx["rounds_left"], 5) * 0.8


def _generic_values(ctx):
    ve, vk = ctx["ve"], ctx["vk"]
    kv = (vk + 0.9) * ctx["aggr"]
    vals = {
        "REST": 3 * ve + 0.05, "THINK": 5 * ve + 0.05, "STEP": ve + 0.35,
        "WALK": 0.30, "RUN": 0.45, "DIVE": 0.55,
        "SHOOT": 0.40 * kv, "QUICK_SHOT": 0.55 * kv,
        "MOVE_AND_SHOOT": 0.42 * kv + 0.30, "SHOOT_AND_MOVE": 0.42 * kv + 0.30,
        "GRENADE": 0.65 * kv + 0.10, "FLAG": 2.0,
    }
    for ab in EFFECT:
        vals["ABILITY_" + ab] = ctx["vab"] + _ability_effect(ab, ctx)
    return vals


# --------------------------------------------------------------------------
# bidding
# --------------------------------------------------------------------------
def _energy_cost(game, player, ctx, bid):
    if bid <= 0:
        return 0.0
    e = player.energy
    cv = lambda v: _checkpoint_value(game, player, "energy", v)
    cost = cv(e) - cv(max(0, e - bid))
    cost += (0.03 + 0.012 * (8 - ctx["round"])) * 2.0 * bid  # liquidity for later auctions
    if e > 26:
        cost *= max(0.3, (32 - e) / 6.0)
    return max(0.0, cost)


def choose_bid_for_player(game, player, profile=None, current_player_slot=None):
    cfg = _cfg(profile)
    # The engine allows one token per player; no legal bid exists if placed.
    if any(s.bidder == player.name for s in game.bid_slots.values()):
        return None
    ctx = _context(game, player)
    vals = _generic_values(ctx)
    k = game.action_count
    n = len(game.players)
    std = sorted((vals[c] for c in sim.PLAYER_ACTION_DECK.elements()), reverse=True)
    base = sum(std[:k])
    options = []
    for number in sorted(game.bid_slots):
        slot = game.bid_slots[number]
        cur = slot.bid_value if slot.bidder is not None else None
        legal = [b for b in BID_VALUES
                 if b <= player.energy and (cur is None or b > cur)]
        if not legal:
            continue
        bid = legal[0]
        merged = sorted(std + [vals.get(c, 0.3) for c in slot.cards], reverse=True)
        card_gain = sum(merged[:k]) - base
        order = cfg["order_weight"] * (n - number) / max(1, n - 1)
        cost = _energy_cost(game, player, ctx, bid)
        options.append({"slot": number, "bid": bid, "utility": card_gain + order - cost,
                        "card_gain": round(card_gain, 3), "order": round(order, 3),
                        "cost": round(cost, 3), "cards": list(slot.cards),
                        "occupied": slot.bidder is not None})
    if not options:
        return None
    best = max(options, key=lambda o: (round(o["utility"], 9), -o["bid"], -o["slot"]))
    _STATS["bids"] += 1
    _record({"type": "bid", "round": ctx["round"], "player": player.name,
             "mode": ctx["mode"], "energy": player.energy,
             "ve": round(ctx["ve"], 3), "chosen": best,
             "alternatives": options,
             "summary": f"{player.name} r{ctx['round']} slot {best['slot']} bid {best['bid']} "
                        f"u={best['utility']:.2f}"}, cfg)
    return (best["slot"], best["bid"])


# --------------------------------------------------------------------------
# planning world model
# --------------------------------------------------------------------------
class _World:
    pass


def _home_key_factory(board, color):
    starts = board.starting_spaces.get(color, set())
    if starts:
        hq = sum(x for x, _ in starts) / len(starts)
        hr = sum(y for _, y in starts) / len(starts)
    else:
        hq = hr = 0.0
    fq, fr = -hq, -hr
    norm = (fq * fq + fr * fr) ** 0.5
    if norm < 1e-9:
        fq, fr, norm = 1.0, 0.0, 1.0
    fq, fr = fq / norm, fr / norm
    lq, lr = -fr, fq

    def key(pos):
        q, r = pos
        return ((q - hq) * fq + (r - hr) * fr, (q - hq) * lq + (r - hr) * lr)
    return key


def _build_world(game, player, ctx):
    w = _World()
    w.game, w.board, w.player, w.ctx = game, game.board, player, ctx
    r = ctx["round"]
    w.round = r
    w.active = dict(ROUND_SCORING.get(r, {}))
    w.next1 = dict(ROUND_SCORING.get(r + 1, {}))
    w.next2 = dict(ROUND_SCORING.get(r + 2, {}))
    w.enemies = [(o.name, u.number, u.position, u.ability)
                 for o in game.players if o is not player
                 for u in o.living_units() if u.position is not None]
    w.occ = set(game.occupied())
    w.start_pos = {u.number: (u.position if (u.alive and u.position is not None) else None)
                   for u in player.units}
    w.start_ab = {u.number: u.ability for u in player.units}
    w.ready = {u.number for u in player.units if u in player.respawn_ready}
    w.energy = player.energy
    key = _home_key_factory(w.board, player.color)
    w.spawn_order = sorted(w.board.starting_spaces.get(player.color, set()), key=key)
    cols = set(w.active) | set(w.next1)
    w.target_cells = [c for c, col in w.board.scoring_colors.items() if col in cols]
    w._cell_cache, w._exp_cache, w._gren_cache = {}, {}, {}
    return w


def _exposure(w, pos, ab):
    key = (pos, ab)
    if key in w._exp_cache:
        return w._exp_cache[key]
    board = w.board
    keep = 1.0
    for (_, _, epos, eab) in w.enemies:
        if epos == pos:
            continue
        line = board.shooting_line(epos, pos)
        if not line or len(line) < 2 or board.shot_blocked_by_wall_or_unit(line, w.occ):
            continue
        cover = board.behind_cover(line)
        if ab == "SNEAKY" and cover:
            continue
        between = len(line) - 2
        dice = sim.adjusted_shoot_dice(between, accuracy=(eab == "ACCURACY"),
                                       dodge=(ab == "DODGE" and not cover))
        success_per_die = 0.5 if cover else (5.0 / 6.0)
        p = 1.0 if dice == 0 else success_per_die ** dice
        keep *= 1.0 - p * PTRY
    risk = max(1.0 - keep, 0.02)
    w._exp_cache[key] = risk
    return risk


def _cell_value(w, pos, ab):
    key = (pos, ab)
    if key in w._cell_cache:
        return w._cell_cache[key]
    c = w.ctx
    color = w.board.scoring_colors.get(pos)
    cur = w.active.get(color, 0) if color else 0
    n1 = w.next1.get(color, 0) if color else 0
    n2 = w.next2.get(color, 0) if color else 0
    risk = _exposure(w, pos, ab)
    loss = c["loss_base"] + ((c["vab"] + 0.9) if ab else 0.0)
    v = cur * (1 - risk) + 0.40 * n1 * (1 - 0.5 * risk) + 0.15 * n2
    if w.target_cells:
        d = min(sim.hex_distance(pos, t) for t in w.target_cells)
        v += 0.14 * (3 - min(d, 3))
    v -= risk * loss * c["riskw"]
    w._cell_cache[key] = v
    return v


def _kill_value(w, name, epos, eab):
    c = w.ctx
    color = w.board.scoring_colors.get(epos)
    v = c["vk"] + 0.85
    if eab:
        v += 0.9 + c["vab"]
    if color:
        v += 0.85 * w.active.get(color, 0)
    if name == c["leader"]:
        v *= 1.12
    return v * c["aggr"]


def _shots(w, pos, ab, rate, occ, exclude=()):
    out = []
    board = w.board
    for (name, num, epos, eab) in w.enemies:
        if (name, num) in exclude:
            continue
        line = board.shooting_line(pos, epos)
        if not line or len(line) < 2 or board.shot_blocked_by_wall_or_unit(line, occ):
            continue
        cover = board.behind_cover(line)
        if eab == "SNEAKY" and cover:
            continue
        between = len(line) - 2
        dice = sim.adjusted_shoot_dice(between * rate, accuracy=(ab == "ACCURACY"),
                                       dodge=(eab == "DODGE" and not cover))
        success_per_die = 0.5 if cover else (5.0 / 6.0)
        p = 1.0 if dice == 0 else success_per_die ** dice
        out.append((p, -between, eab is not None, name, num, epos, eab))
    out.sort(key=lambda t: (t[0], t[1], t[2], t[4]), reverse=True)
    return out


def _shot_value(w, pos, ab, rate, occ, shots=1):
    """Expected value of up to `shots` shots; returns (value, first_target, p)."""
    total, first, first_p, excl = 0.0, None, 0.0, set()
    for i in range(shots):
        opts = _shots(w, pos, ab, rate, occ, excl)
        if not opts:
            break
        p, _, _, name, num, epos, eab = opts[0]
        total += p * _kill_value(w, name, epos, eab) * STALE
        excl.add((name, num))
        if i == 0:
            first, first_p = (name, num), p
    if first is None:
        total = 0.04 * w.ctx["vk"]  # latent option value
    return total, first, first_p


def _bfs_dests(w, start, steps, occ_wo_self):
    board = w.board
    seen = {start: None}
    layer = [start]
    depth = 0
    last = [start]
    while layer and depth < steps:
        nxt = []
        for pos in layer:
            for nb in sim.neighbors(pos):
                if nb in seen or not board.can_step(pos, nb, occ_wo_self):
                    continue
                seen[nb] = pos
                nxt.append(nb)
        if not nxt:
            break
        depth += 1
        last = nxt
        layer = nxt
    if depth == 0:
        return [], seen
    return last, seen


def _dive_dests(w, start, occ_wo_self):
    best, out = 0, []
    for d in sim.HEX_DIRECTIONS:
        cur, path = start, []
        for _ in range(3):
            nxt = sim.hex_add(cur, d)
            if not w.board.can_step(cur, nxt, occ_wo_self):
                break
            path.append(nxt)
            cur = nxt
        if len(path) > best:
            best, out = len(path), []
        if path and len(path) == best:
            out.append(path)
    return out


def _move_candidates(w, start, card, ab, occ):
    """Return list of (dest, path) reachable by the engine's full-length rule."""
    occ2 = occ - {start}
    if card == "DIVE":
        return [(p[-1], p) for p in _dive_dests(w, start, occ2)]
    steps = MOVE_STEPS[card]
    if card == "WALK" and ab == "FAST":
        steps = 2
    dests, parents = _bfs_dests(w, start, steps, occ2)
    out = []
    for d in dests:
        path, cur = [], d
        while cur != start:
            path.append(cur)
            cur = parents[cur]
        out.append((d, path[::-1]))
    return out


def _gren_enemy_table(w, pos):
    if pos in w._gren_cache:
        return w._gren_cache[pos]
    board = w.board
    table = []
    for token in board.cells:
        if not board.can_place_grenade(pos, token):
            continue
        if not any(sim.hex_distance(token, e[2]) <= 3 for e in w.enemies):
            continue
        ev = 0.0
        for (name, _, epos, eab) in w.enemies:
            ev += _gren_hit(w, token, epos) * _kill_value(w, name, epos, eab)
        table.append((ev, token))
    table.sort(key=lambda t: (-t[0], t[1]))
    w._gren_cache[pos] = table[:8]
    return w._gren_cache[pos]


def _gren_hit(w, token, upos):
    dice = sim.grenade_dice_for_target(token, upos)
    if dice is None or w.board.grenade_wall_blocks(token, upos):
        return 0.0
    cover = w.board.behind_cover(sim.hex_line(token, upos))
    return (0.5 if cover else 5 / 6) ** dice


def _grenade_value(w, pos, own_positions):
    best = (0.03 * w.ctx["vk"], None)
    for ev, token in _gren_enemy_table(w, pos):
        pen = 0.0
        for un, up in own_positions.items():
            if up is None:
                continue
            h = _gren_hit(w, token, up)
            if h > 0:
                ab = w.cur_ab_for_eval.get(un)
                pen += h * (w.ctx["loss_base"] + ((w.ctx["vab"] + 0.9) if ab else 0.0))
        val = (ev - pen) * GRENADE_STALE
        if val > best[0]:
            best = (val, token)
    return best


# --------------------------------------------------------------------------
# plan evaluation
# --------------------------------------------------------------------------
def _evaluate(w, seq, trace=False):
    pos = dict(w.start_pos)
    ab = dict(w.start_ab)
    w.cur_ab_for_eval = ab
    occ = set(w.occ)
    ready = set(w.ready)
    energy = w.energy
    ctx = w.ctx
    ve0 = ctx["ve"]
    total = 0.0
    steps = []

    def ve_now():
        return ve0 * (max(0.25, (32 - energy) / 8.0) if energy > 24 else 1.0)

    def gain(amount, unit):
        nonlocal energy
        amt = amount + (1 if ab.get(unit) == "SMART" else 0)
        got = min(32, energy + amt) - energy
        energy += got
        return got

    for idx, (card, un) in enumerate(seq):
        info = {"idx": idx, "card": card, "unit": un}
        val = 0.0
        if un in ready:
            ready.discard(un)
            spawn = next((c for c in w.spawn_order if c not in occ), None)
            if spawn is not None:
                pos[un] = spawn
                occ.add(spawn)
            info.update(note="respawn consumes this action", to=pos.get(un))
            steps.append(info)
            continue
        p0 = pos.get(un)
        if p0 is None:
            val -= 0.02
            info.update(note="unit off-board; action wasted")
            steps.append(info)
            total += val
            continue
        a = ab.get(un)
        info["from"] = p0
        if card in ("REST", "THINK"):
            got = gain(3 if card == "REST" else 5, un)
            val += got * ve_now()
            info["note"] = f"+{got} energy"
        elif card == "FLAG":
            val += 2.0 * (1 - 0.3 * _exposure(w, p0, a))
            info["note"] = "flag +2 VP"
        elif card.startswith("ABILITY_"):
            new = card.split("_", 1)[1]
            if a:
                val += 0.03
                info["note"] = f"replaces {a}; little value"
            else:
                risk = _exposure(w, p0, a)
                eff = _ability_effect(new, ctx)
                if new == "DODGE":
                    eff *= 0.5 + risk * 1.5
                elif new == "SNEAKY":
                    eff *= 1.3 if any(n in w.board.barrels for n in sim.neighbors(p0)) else 0.8
                val += (ctx["vab"] + eff) * (1 - 0.6 * risk)
                ab[un] = new
                info["note"] = f"gain {new}"
        elif card == "SHOOT":
            v, tgt, p = _shot_value(w, p0, a, 1, occ)
            val += v
            info.update(target=tgt, p_hit=round(p, 3))
        elif card == "QUICK_SHOT":
            v, tgt, p = _shot_value(w, p0, a, 2, occ, shots=2)
            val += v
            info.update(target=tgt, p_hit=round(p, 3))
        elif card == "GRENADE":
            v, token = _grenade_value(w, p0, pos)
            val += v
            info.update(token=token)
        elif card in MOVE_STEPS:
            if card == "SHOOT_AND_MOVE":
                v, tgt, p = _shot_value(w, p0, a, 2, occ)
                val += v
                info.update(target=tgt, p_hit=round(p, 3))
            cands = _move_candidates(w, p0, card, a, occ)
            if cands:
                scored = sorted(((_cell_value(w, d, a), d, path) for d, path in cands),
                                key=lambda t: (-t[0], t[1]))
                _, dest, path = scored[0]
                if card == "MOVE_AND_SHOOT":
                    top = scored[:3]
                    wts = (0.5, 0.3, 0.2)[:len(top)]
                    s = sum(wts)
                    acc = 0.0
                    for (cv_, d_, _), wt in zip(top, wts):
                        o2 = (occ - {p0}) | {d_}
                        acc += wt / s * _shot_value(w, d_, a, 2, o2)[0]
                    val += acc
                    t1 = _shots(w, dest, a, 2, (occ - {p0}) | {dest})
                    if t1:
                        info.update(target=(t1[0][3], t1[0][4]), p_hit=round(t1[0][0], 3))
                occ.discard(p0)
                occ.add(dest)
                pos[un] = dest
                info.update(to=dest, path=list(path))
            else:
                info["note"] = "blocked; no movement"
            if a == "STAMINA":
                e0 = energy
                energy = min(32, energy + 1)
                val += (energy - e0) * ve_now()
            if card == "STEP":
                val += gain(1, un) * ve_now()
        total += val
        info["value"] = round(val, 3)
        steps.append(info)

    for un, p in pos.items():
        if p is not None:
            total += _cell_value(w, p, ab.get(un)) + 0.45
    if trace:
        return total, steps, pos
    return total


# --------------------------------------------------------------------------
# search
# --------------------------------------------------------------------------
def _valid(seq, avail):
    per = Counter(u for _, u in seq)
    if any(v > 2 for v in per.values()):
        return False
    return not (Counter(c for c, _ in seq) - avail)


def _search(w, avail, k, units, rng, cfg):
    vals = _generic_values(w.ctx)
    cache = {}

    def ev(seq):
        key = tuple(seq)
        if key not in cache:
            cache[key] = _evaluate(w, seq)
        return cache[key]

    pool = list(avail.elements())
    on_board = [u for u in units if w.start_pos.get(u) is not None or u in w.ready]
    best_seq, best_val = None, None
    for restart in range(cfg["restarts"]):
        order = sorted(pool, key=lambda c: -(vals.get(c, 0.3) + rng.random() * (0.2 + 0.4 * restart)))
        cards = order[:k]
        cap = Counter()
        seq = []
        base_units = on_board or list(units)
        for c in cards:
            cands = [u for u in base_units if cap[u] < 2] or [u for u in units if cap[u] < 2]
            u = rng.choice(cands)
            cap[u] += 1
            seq.append((c, u))
        cur, cur_v = seq, ev(seq)
        iters = cfg["search_iterations"]
        for it in range(iters):
            temp = 0.12 * (1 - it / max(1, iters))
            cand = list(cur)
            m = rng.random()
            i = rng.randrange(k)
            if m < 0.35:
                u = rng.choice(units)
                cand[i] = (cand[i][0], u)
            elif m < 0.50:
                j = rng.randrange(k)
                cand[i], cand[j] = cand[j], cand[i]
            elif m < 0.70:
                j = rng.randrange(k)
                (ci, ui), (cj, uj) = cand[i], cand[j]
                cand[i], cand[j] = (ci, uj), (cj, ui)
            elif m < 0.90:
                unused = Counter(avail) - Counter(c for c, _ in cand)
                choices = list(unused.elements())
                if not choices:
                    continue
                cand[i] = (rng.choice(choices), cand[i][1])
            else:
                j = rng.randrange(k)
                item = cand.pop(i)
                cand.insert(j, item)
            if not _valid(cand, avail):
                continue
            v = ev(cand)
            if v >= cur_v - temp * rng.random():
                cur, cur_v = cand, v
            if best_val is None or cur_v > best_val:
                best_seq, best_val = list(cur), cur_v
        if best_val is None or cur_v > best_val:
            best_seq, best_val = list(cur), cur_v
    return best_seq, best_val


def _fallback_plan(game, player):
    avail = Counter(sim.PLAYER_ACTION_DECK)
    avail.update(game.bid_cards.get(player.name, []))
    order = ["FLAG", "THINK", "SHOOT", "REST", "STEP", "WALK", "RUN"]
    cards = sorted(avail.elements(), key=lambda c: (order.index(c) if c in order else 99, c))
    cards = cards[:game.action_count]
    units = [u.number for u in player.units]
    cap = Counter()
    plan = []
    for c in cards:
        u = min((n for n in units if cap[n] < 2), key=lambda n: (cap[n], n))
        cap[u] += 1
        plan.append(engine.PlannedAction(c, u))
    return plan


def plan_actions_for_player(game, player, profile=None):
    cfg = _cfg(profile)
    t0 = time.time()
    k = game.action_count
    try:
        ctx = _context(game, player)
        w = _build_world(game, player, ctx)
        avail = Counter(sim.PLAYER_ACTION_DECK)
        avail.update(c.upper() for c in game.bid_cards.get(player.name, []))
        units = [u.number for u in player.units]
        seed_src = repr((cfg["seed"], ctx["round"], player.name, player.energy,
                         sorted(avail.items()), tuple(sorted(w.start_pos.items(), key=lambda t: t[0]))))
        rng = random.Random(zlib.crc32(seed_src.encode()))
        seq, val = _search(w, avail, k, units, rng, cfg)
        total, steps, final_pos = _evaluate(w, seq, trace=True)
        plan = []
        for (card, un), st in zip(seq, steps):
            pa = engine.PlannedAction(card, un)
            if st.get("path"):
                pa.path = list(st["path"])
            tgt = st.get("target")
            if tgt and card in SHOOT_CARDS:
                pa.target_player, pa.target_unit_number = tgt
                if card == "QUICK_SHOT":
                    pa.targets = [tgt]
            if card == "GRENADE" and st.get("token") is not None:
                pa.grenade_token = st["token"]
            plan.append(pa)
        err = None
    except Exception as exc:  # never crash a tournament; fall back to a legal plan
        _STATS["fallbacks"] += 1
        _STATS["last_error"] = repr(exc)
        plan = _fallback_plan(game, player)
        ctx, total, steps, final_pos, err = ({"round": game.round_index + 1, "mode": "fallback"},
                                             0.0, [], {}, repr(exc))
    dt = time.time() - t0
    _STATS["plans"] += 1
    _STATS["plan_seconds"] += dt
    _record({"type": "plan", "round": ctx.get("round"), "player": player.name,
             "mode": ctx.get("mode"), "estimated_value": round(total, 3),
             "ve": round(ctx.get("ve", 0), 3) if "ve" in ctx else None,
             "actions": steps, "final_positions": {k_: v_ for k_, v_ in final_pos.items()},
             "seconds": round(dt, 3), "error": err,
             "summary": f"{player.name} r{ctx.get('round')} "
                        + ", ".join(f"{a.card}@u{a.unit_number}" for a in plan)}, cfg)
    return plan
