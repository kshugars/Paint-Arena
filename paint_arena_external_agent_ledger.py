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
AGENT_VERSION = "2.2"   # 2.1: rotation-symmetric (Cartesian) tie-breaks, six personalities, Baseline personality label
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
    "order_weight": None,    # None = use the personality's value
    "personality": "normal", # default personality when profile does not name one
}

LAST_DECISION: dict = {}
_HISTORY: list = []
_LAST_PLAN_DIAGNOSTICS = {}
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
GRENADE_STALE = 0.70  # discount on grenade expectations (positions drift)


# --------------------------------------------------------------------------
# personalities (all weights are multipliers on Ledger's baseline valuation)
# --------------------------------------------------------------------------
DEFAULT_PARAMS = {
    "kill_mult": 1.0,       # scales the value of eliminating enemy units
    "risk_mult": 1.0,       # scales the penalty for exposure to enemy fire
    "loss_mult": 1.0,       # scales the value placed on own units (survival)
    "ptry": 0.38,           # assumed chance an enemy with a line fires at a unit
    "stale": 0.78,          # discount on shot expectations (others move first)
    "energy_mult": 1.0,     # scales energy value (and the ledger cost of bids)
    "bid_cost_mult": 1.0,   # extra scaling of what a bid costs
    "order_weight": 0.55,   # VP value of earliest slot vs latest slot
    "ability_mult": 1.0,    # scales ability track value and ability effects
    "cell_mult": 1.0,       # scales scoring-cell value
    "flag_value": 2.0,      # VP value assigned to a FLAG card
    "shot_mult": 1.0,       # scales SHOOT / QUICK_SHOT style card value
    "grenade_mult": 1.0,    # scales grenade value
    "ff_mult": 1.0,         # scales friendly-fire penalty for grenades
}

PERSONALITIES = {
    "normal": {"label": "Baseline",
               "blurb": "Balanced planner that values scoring, useful attacks, and timely initiative.",
               "params": {"kill_mult": 1.20, "risk_mult": 0.90, "stale": 0.84,
                          "energy_mult": 0.95, "order_weight": 0.72,
                          "ability_mult": 1.08, "cell_mult": 1.40,
                          "flag_value": 2.15, "shot_mult": 1.18,
                          "grenade_mult": 1.08}},
    "rusher": {"label": "Rusher",
               "blurb": "Prioritizes eliminations and earlier action order, but still contests scoring spaces.",
               "params": {"kill_mult": 1.55, "risk_mult": 0.68, "shot_mult": 1.38,
                          "order_weight": 1.0, "cell_mult": 0.98}},
    "turtle": {"label": "Turtle",
               "blurb": "Protects units and respawn progress while still moving toward scoring spaces.",
               "params": {"risk_mult": 1.55, "loss_mult": 1.32, "kill_mult": 0.78,
                          "ptry": 0.46, "order_weight": 0.42, "cell_mult": 1.22}},
    "banker": {"label": "Banker",
               "blurb": "Values energy and efficient bids, without ignoring board position.",
               "params": {"energy_mult": 1.85, "bid_cost_mult": 1.48,
                          "order_weight": 0.28, "cell_mult": 1.18}},
    "zone_holder": {"label": "Zone Holder",
                    "blurb": "Prioritizes scoring spaces and flags, with enough combat value to defend them.",
                    "params": {"cell_mult": 1.82, "flag_value": 2.8, "shot_mult": 0.82,
                               "kill_mult": 0.94}},
    "demolitionist": {"label": "Demolitionist",
                      "blurb": "Seeks valuable grenade opportunities but accounts for friendly fire.",
                      "params": {"grenade_mult": 1.85, "ff_mult": 0.65,
                                 "kill_mult": 1.22, "shot_mult": 1.08}},
}
ALIASES = {"ledger": "normal", "ledger_normal": "normal", "baseline": "normal"}


def list_personalities():
    return {k: {"label": v["label"], "blurb": v["blurb"],
                "params": dict(v["params"])} for k, v in PERSONALITIES.items()}


def _norm_name(x):
    x = str(x).strip().lower().replace("-", "_").replace(" ", "_")
    x = ALIASES.get(x, x)
    if x.startswith("ledger_") and x != "ledger_":
        x = ALIASES.get(x[len("ledger_"):], x[len("ledger_"):])
    return x


def _resolve_personality(profile, cfg):
    """profile may be a name string, a dict, or an object with a .name.

    Unknown objects/names fall back to cfg['personality'] (default baseline).
    """
    name, overrides = None, {}
    if isinstance(profile, str):
        name = profile
    elif isinstance(profile, dict):
        name = profile.get("personality") or profile.get("name")
        overrides = {k: v for k, v in profile.items() if k in DEFAULT_PARAMS}
    elif profile is not None and isinstance(getattr(profile, "name", None), str):
        name = profile.name
    key = _norm_name(name) if name else None
    if key not in PERSONALITIES:
        key = _norm_name(cfg.get("personality", "normal"))
        if key not in PERSONALITIES:
            key = "normal"
    params = dict(DEFAULT_PARAMS)
    params.update(PERSONALITIES[key]["params"])
    params.update(overrides)
    if cfg.get("order_weight") is not None:
        params["order_weight"] = cfg["order_weight"]
    return key, params


def _setup(game, player, profile, cfg):
    return _resolve_personality(profile, cfg)


def make_agent_functions(personality, **overrides):
    """Return (choose_bid_fn, plan_fn) hard-wired to one personality.

    Same signatures as the module-level API, so a harness can register one
    callable pair per personality. `profile` is ignored by these wrappers
    unless it is a dict of parameter overrides.
    """
    key = _norm_name(personality)
    if key not in PERSONALITIES:
        raise KeyError(personality)

    def _prof(profile):
        d = {"personality": key}
        d.update(overrides)
        if isinstance(profile, dict):
            d.update({k: v for k, v in profile.items() if k != "personality"})
        return d

    def bid(game, player, profile=None, current_player_slot=None):
        return choose_bid_for_player(game, player, _prof(profile), current_player_slot)

    def plan(game, player, profile=None):
        return plan_actions_for_player(game, player, _prof(profile))

    bid.__name__, plan.__name__ = f"choose_bid_{key}", f"plan_actions_{key}"
    return bid, plan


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
            if k in profile and k != "personality":
                cfg[k] = profile[k]
    return cfg


def get_agent_diagnostics():
    return {
        "name": AGENT_NAME,
        "version": AGENT_VERSION,
        "identity": AGENT_IDENTITY,
        "config": dict(CONFIG),
        "stats": dict(_STATS),
        "modes": ["accrue", "contest", "guard", "scramble"],
        "personalities": list_personalities(),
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


def _context(game, player, params):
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
    ve *= params["energy_mult"]
    vab *= params["ability_mult"]
    return {"round": r, "rounds_left": rounds_left, "ve": ve, "vk": vk, "vab": vab,
            "vr": vr, "mode": mode, "aggr": aggr * params["kill_mult"],
            "riskw": riskw * params["risk_mult"], "lead": lead,
            "loss_base": (vr + 1.35 + 0.4 * vk) * params["loss_mult"],
            "leader": leader, "p": params}


def _ability_effect(ab, ctx):
    return EFFECT[ab] * min(ctx["rounds_left"], 5) * 0.8 * ctx["p"]["ability_mult"]


def _generic_values(ctx):
    ve, vk = ctx["ve"], ctx["vk"]
    kv = (vk + 0.9) * ctx["aggr"]
    sm, gm = ctx["p"]["shot_mult"], ctx["p"]["grenade_mult"]
    vals = {
        "REST": 3 * ve + 0.05, "THINK": 5 * ve + 0.05, "STEP": ve + 0.35,
        "WALK": 0.30, "RUN": 0.45, "DIVE": 0.55,
        "SHOOT": 0.40 * kv * sm, "QUICK_SHOT": 0.55 * kv * sm,
        "MOVE_AND_SHOOT": 0.42 * kv * sm + 0.30, "SHOOT_AND_MOVE": 0.42 * kv * sm + 0.30,
        "GRENADE": (0.65 * kv + 0.10) * gm, "FLAG": ctx["p"]["flag_value"],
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
    cost *= ctx["p"]["energy_mult"] * ctx["p"]["bid_cost_mult"]
    return max(0.0, cost)


def choose_bid_for_player(game, player, profile=None, current_player_slot=None):
    cfg = _cfg(profile)
    # The engine allows one token per player; no legal bid exists if placed.
    if any(s.bidder == player.name for s in game.bid_slots.values()):
        return None
    pname, params = _setup(game, player, profile, cfg)
    ctx = _context(game, player, params)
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
        order = params["order_weight"] * (n - number) / max(1, n - 1)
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
             "personality": pname, "mode": ctx["mode"], "energy": player.energy,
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


def _cartesian_frame(board, color):
    """(forward, lateral) key in true Cartesian coordinates relative to the player's own start
    zone. Unlike axial (q, r) dot products it is exactly rotation-symmetric, so tie-breaks do not
    favour particular absolute directions."""
    import math
    cart = lambda p: (p[0] + p[1] / 2.0, p[1] * math.sqrt(3) / 2.0)
    starts = [cart(c) for c in board.starting_spaces.get(color, set())] or [(0.0, 0.0)]
    hx = sum(p[0] for p in starts) / len(starts)
    hy = sum(p[1] for p in starts) / len(starts)
    fx, fy = -hx, -hy
    norm = (fx * fx + fy * fy) ** 0.5 or 1.0
    fx, fy = fx / norm, fy / norm
    lx, ly = -fy, fx

    def key(pos):
        x, y = cart(pos)
        return ((x - hx) * fx + (y - hy) * fy, (x - hx) * lx + (y - hy) * ly)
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
    w.frame = _cartesian_frame(w.board, player.color)  # rotation-symmetric tie-breaks
    w.spawn_order = sorted(w.board.starting_spaces.get(player.color, set()), key=key)
    cols = set(w.active) | set(w.next1) | set(w.next2)
    w.target_cells = [c for c, col in w.board.scoring_colors.items() if col in cols]
    w.near_term_targets = [
        (c, 1.0 if col in w.active else (0.55 if col in w.next1 else 0.28))
        for c, col in w.board.scoring_colors.items()
        if col in cols
    ]
    w._cell_cache, w._exp_cache, w._gren_cache = {}, {}, {}
    return w


def _tie(w, pos):
    """Deterministic tie-break that depends only on the cell's position relative to the
    player's own start zone (not on absolute board coordinates), so equal-valued choices
    are made identically for every seat on a rotationally symmetric board."""
    fwd, lat = w.frame(pos)
    return (-round(fwd, 6), -round(lat, 6))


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
        p = 1.0 if dice == 0 else 1.0 - (0.5 if cover else 1 / 6) ** dice
        keep *= 1.0 - p * w.ctx["p"]["ptry"]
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
    v = cur * (1 - risk) + 0.48 * n1 * (1 - 0.5 * risk) + 0.22 * n2
    if w.near_term_targets:
        # Approach value is weighted by how soon each color scores; this is
        # just a handful of hex-distance lookups, not a path search.
        approach = max(
            (weight * (2.8 - min(sim.hex_distance(pos, target), 4))
             for target, weight in w.near_term_targets), default=0.0)
        v += 0.22 * approach
    v *= c["p"]["cell_mult"]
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
        p = 1.0 if dice == 0 else 1.0 - (0.5 if cover else 1 / 6) ** dice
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
        total += p * _kill_value(w, name, epos, eab) * w.ctx["p"]["stale"] * w.ctx["p"]["shot_mult"]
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
    table.sort(key=lambda t: (-round(t[0], 9), _tie(w, t[1])))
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
                pen += h * (w.ctx["loss_base"] + ((w.ctx["vab"] + 0.9) if ab else 0.0)) * w.ctx["p"]["ff_mult"]
        val = (ev * w.ctx["p"]["grenade_mult"] - pen) * GRENADE_STALE
        if val > best[0]:
            best = (val, token)
    return best


# --------------------------------------------------------------------------
# plan evaluation
# --------------------------------------------------------------------------
def _predict_spawn(w, occ):
    """Where the engine would put a respawning unit, asked of its own placement helper on
    scratch objects (nothing real is touched), so it matches whichever rule is installed."""
    from types import SimpleNamespace
    ghost = SimpleNamespace(position=None, alive=False)
    tmp = SimpleNamespace(color=w.player.color, respawn_ready=[ghost])
    try:
        ok = sim.place_respawned_unit(tmp, ghost, w.board, set(occ))
    except Exception:
        ok = False
    return ghost.position if ok else None


def _evaluate(w, seq, trace=False, profile=None):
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
        action_t0 = time.perf_counter() if profile is not None else None
        info = {"idx": idx, "card": card, "unit": un}
        val = 0.0
        if un in ready:
            ready.discard(un)
            spawn = _predict_spawn(w, occ)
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
            val += ctx["p"]["flag_value"] * (1 - 0.3 * _exposure(w, p0, a))
            info["note"] = f"flag +{ctx['p']['flag_value']:g} VP"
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
                                key=lambda t: (-round(t[0], 9), _tie(w, t[1])))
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
        if profile is not None:
            elapsed = time.perf_counter() - action_t0
            bucket = profile.setdefault("action_types", {}).setdefault(card, {"calls": 0, "seconds": 0.0, "max_seconds": 0.0})
            bucket["calls"] += 1
            bucket["seconds"] += elapsed
            bucket["max_seconds"] = max(bucket["max_seconds"], elapsed)

    if profile is not None:
        profile["final_board_scoring_calls"] = profile.get("final_board_scoring_calls", 0) + len(pos)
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


def _search(w, avail, k, units, rng, cfg, diagnostics=None):
    vals = _generic_values(w.ctx)
    cache = {}
    eval_seconds = 0.0
    eval_max_seconds = 0.0
    cache_hits = 0
    eval_durations = []
    eval_action_profile = {}
    slowest_candidates = []

    def ev(seq):
        nonlocal eval_seconds, eval_max_seconds, cache_hits
        key = tuple(seq)
        if key not in cache:
            et0 = time.perf_counter()
            cache[key] = _evaluate(w, seq, profile=eval_action_profile)
            elapsed = time.perf_counter() - et0
            eval_seconds += elapsed
            eval_max_seconds = max(eval_max_seconds, elapsed)
            eval_durations.append(elapsed)
            slowest_candidates.append((elapsed, tuple(seq)))
            slowest_candidates.sort(key=lambda item: item[0], reverse=True)
            del slowest_candidates[5:]
        else:
            cache_hits += 1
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
    if diagnostics is not None:
        ordered = sorted(eval_durations)
        def percentile(q):
            if not ordered:
                return 0.0
            return round(ordered[min(len(ordered)-1, int((len(ordered)-1)*q))], 6)
        action_summary = {
            card: {"calls": data["calls"], "seconds": round(data["seconds"], 6),
                   "avg_seconds": round(data["seconds"] / max(1, data["calls"]), 6),
                   "max_seconds": round(data["max_seconds"], 6)}
            for card, data in sorted(eval_action_profile.get("action_types", {}).items(),
                                     key=lambda item: item[1]["seconds"], reverse=True)
        }
        diagnostics.update(candidate_unique=len(cache), candidate_cache_hits=cache_hits,
                           candidate_eval_seconds=round(eval_seconds, 6),
                           candidate_eval_max_seconds=round(eval_max_seconds, 6),
                           candidate_eval_p50_seconds=percentile(0.50),
                           candidate_eval_p90_seconds=percentile(0.90),
                           candidate_eval_p95_seconds=percentile(0.95),
                           candidate_eval_under_1ms=sum(x < .001 for x in ordered),
                           candidate_eval_1_to_10ms=sum(.001 <= x < .010 for x in ordered),
                           candidate_eval_10_to_50ms=sum(.010 <= x < .050 for x in ordered),
                           candidate_eval_over_50ms=sum(x >= .050 for x in ordered),
                           candidate_eval_action_types=action_summary,
                           candidate_eval_slowest_sequences=[
                               {"seconds": round(elapsed, 6),
                                "actions": [f"{card}@u{unit}" for card, unit in seq]}
                               for elapsed, seq in slowest_candidates])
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
    t0 = time.perf_counter()
    diag = {}
    stage_t = time.perf_counter()
    k = game.action_count
    pname = _norm_name(cfg.get("personality", "normal"))
    try:
        pname, params = _setup(game, player, profile, cfg)
        diag["setup_seconds"] = round(time.perf_counter() - stage_t, 6)
        stage_t = time.perf_counter()
        ctx = _context(game, player, params)
        diag["context_seconds"] = round(time.perf_counter() - stage_t, 6)
        stage_t = time.perf_counter()
        w = _build_world(game, player, ctx)
        diag["world_seconds"] = round(time.perf_counter() - stage_t, 6)
        diag["units_in_plan"] = len(player.units)
        diag["actions_in_plan"] = k
        avail = Counter(sim.PLAYER_ACTION_DECK)
        avail.update(c.upper() for c in game.bid_cards.get(player.name, []))
        units = [u.number for u in player.units]
        seed_src = repr((cfg["seed"], pname, ctx["round"], player.name, player.energy,
                         sorted(avail.items()),
                         tuple((n_, None if p_ is None else tuple(round(v_, 4) + 0.0 for v_ in w.frame(p_)))
                               for n_, p_ in sorted(w.start_pos.items(), key=lambda t: t[0]))))
        rng = random.Random(zlib.crc32(seed_src.encode()))
        stage_t = time.perf_counter()
        seq, val = _search(w, avail, k, units, rng, cfg, diag)
        diag["search_seconds"] = round(time.perf_counter() - stage_t, 6)
        stage_t = time.perf_counter()
        total, steps, final_pos = _evaluate(w, seq, trace=True)
        diag["final_evaluation_seconds"] = round(time.perf_counter() - stage_t, 6)
        stage_t = time.perf_counter()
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
        diag["plan_assembly_seconds"] = round(time.perf_counter() - stage_t, 6)
        err = None
    except Exception as exc:  # never crash a tournament; fall back to a legal plan
        _STATS["fallbacks"] += 1
        _STATS["last_error"] = repr(exc)
        plan = _fallback_plan(game, player)
        ctx, total, steps, final_pos, err = ({"round": game.round_index + 1, "mode": "fallback"},
                                             0.0, [], {}, repr(exc))
    dt = time.perf_counter() - t0
    diag["total_seconds"] = round(dt, 6)
    diag["fallback_used"] = bool(err)
    global _LAST_PLAN_DIAGNOSTICS
    _LAST_PLAN_DIAGNOSTICS = dict(diag)
    _STATS["plans"] += 1
    _STATS["plan_seconds"] += dt
    _record({"type": "plan", "round": ctx.get("round"), "player": player.name,
             "personality": pname, "mode": ctx.get("mode"), "estimated_value": round(total, 3),
             "ve": round(ctx.get("ve", 0), 3) if "ve" in ctx else None,
             "actions": steps, "final_positions": {k_: v_ for k_, v_ in final_pos.items()},
             "seconds": round(dt, 3), "error": err,
             "summary": f"{player.name} r{ctx.get('round')} "
                        + ", ".join(f"{a.card}@u{a.unit_number}" for a in plan)}, cfg)
    return plan
