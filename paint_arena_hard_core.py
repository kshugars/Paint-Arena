"""Compact, fast model of the Paint Arena rules used by the Hard AI for look-ahead.

It mirrors paint_arena_engine_v19 / paint_arena_sim_v16 exactly (see
tests/test_hard_ai.py for the differential tests) but stores the board as
integer-indexed tables and unit occupancy as a bit mask, so thousands of rounds
can be simulated per second in plain CPython.

Nothing here reads or changes live game objects.
"""
from __future__ import annotations

import paint_arena_engine_v19 as engine

sim = engine.sim

CARD_NAMES = (
    "REST", "RUN", "SHOOT", "STEP", "WALK", "DIVE", "FLAG", "GRENADE",
    "MOVE_AND_SHOOT", "QUICK_SHOT", "SHOOT_AND_MOVE", "THINK",
    "ABILITY_ACCURACY", "ABILITY_DODGE", "ABILITY_FAST", "ABILITY_SMART",
    "ABILITY_SNEAKY", "ABILITY_STAMINA",
)
CARD_ID = {name: i for i, name in enumerate(CARD_NAMES)}
(REST, RUN, SHOOT, STEP, WALK, DIVE, FLAG, GRENADE, MOVE_SHOOT, QUICK_SHOT,
 SHOOT_MOVE, THINK, AB_ACC, AB_DOD, AB_FAST, AB_SMART, AB_SNEAK,
 AB_STAM) = range(18)

IS_MOVE = tuple(c in (RUN, STEP, WALK, DIVE, MOVE_SHOOT, SHOOT_MOVE) for c in range(18))
IS_SHOOT = tuple(c in (SHOOT, MOVE_SHOOT, QUICK_SHOT, SHOOT_MOVE) for c in range(18))
BASE_STEPS = {RUN: 2, STEP: 1, WALK: 1, DIVE: 3, MOVE_SHOOT: 1, SHOOT_MOVE: 1}

NONE, ACCURACY, DODGE, FAST, SMART, SNEAKY, STAMINA = range(7)
ABILITY_NAMES = (None, "ACCURACY", "DODGE", "FAST", "SMART", "SNEAKY", "STAMINA")
ABILITY_ID = {n: i for i, n in enumerate(ABILITY_NAMES)}

COLOR_NAMES = ("green", "blue", "red")

# Unit status
ON_BOARD, DEAD, READY = 0, 1, 2

# Hit probability by dice count (open shot: only NO misses; cover: NO/BLOCKED).
P_OPEN = tuple((5.0 / 6.0) ** d for d in range(24))
P_COVER = tuple(0.5 ** d for d in range(24))


class CBoard:
    """Static geometry of one board, compiled to integer tables."""

    def __init__(self, board):
        cells = sorted(board.cells)
        self.cells = cells
        self.n = n = len(cells)
        ix = {c: i for i, c in enumerate(cells)}
        self.ix = ix
        barrels = board.barrels
        walls = board.walls

        def legal(a, b):
            return (b in board.cells and b not in barrels
                    and sim.edge_key(a, b) not in walls)

        self.nb = [tuple(ix[d] for d in sim.neighbors(c) if legal(c, d)) for c in cells]

        # All-pairs walking distance through legal board edges. Unlike
        # hex_distance, this respects walls, barrels, and board boundaries.
        self.wdist = []
        for source in range(n):
            distances = [99] * n
            distances[source] = 0
            frontier = [source]
            head = 0
            while head < len(frontier):
                cur = frontier[head]
                head += 1
                next_distance = distances[cur] + 1
                for nxt in self.nb[cur]:
                    if distances[nxt] > next_distance:
                        distances[nxt] = next_distance
                        frontier.append(nxt)
            self.wdist.append(distances)

        self.ray = []
        for c in cells:
            row = []
            for d in sim.HEX_DIRECTIONS:
                x = sim.hex_add(c, d)
                row.append(ix[x] if legal(c, x) else -1)
            self.ray.append(tuple(row))
        self.color = [COLOR_NAMES.index(board.scoring_colors[c])
                      if board.scoring_colors.get(c) in COLOR_NAMES else -1
                      for c in cells]
        self.dist = [[sim.hex_distance(a, b) for b in cells] for a in cells]
        self.barrel_adj = [sum(1 for d in sim.neighbors(c) if d in barrels) for c in cells]

        # line[shooter][target] = (mask of cells in between, dice spaces, cover)
        self.line = [[None] * n for _ in range(n)]
        for i, a in enumerate(cells):
            for j, b in enumerate(cells):
                if i == j:
                    continue
                path = board.shooting_line(a, b)
                if path is None:
                    continue
                blocked = False
                for p, q in zip(path, path[1:]):
                    if (p not in board.cells or q not in board.cells
                            or sim.edge_key(p, q) in walls):
                        blocked = True
                        break
                if blocked:
                    continue
                mask = 0
                for p in path[1:-1]:
                    mask |= 1 << ix[p]
                self.line[i][j] = (mask, max(0, len(path) - 2),
                                   board.cover_between(a, b) is not None)

        # BFS walking distance to the nearest cell of each scoring colour.
        self.cdist = []
        for colour in range(3):
            d = [99] * n
            frontier = [i for i in range(n) if self.color[i] == colour]
            for i in frontier:
                d[i] = 0
            head = 0
            while head < len(frontier):
                cur = frontier[head]
                head += 1
                for nxt in self.nb[cur]:
                    if d[nxt] > d[cur] + 1:
                        d[nxt] = d[cur] + 1
                        frontier.append(nxt)
            self.cdist.append(d)

        self.homes = {}
        for colour, starts in board.starting_spaces.items():
            if not starts:
                continue
            hq = sum(q for q, _ in starts) / len(starts)
            hr = sum(r for _, r in starts) / len(starts)
            fq, fr = -hq, -hr
            norm = (fq * fq + fr * fr) ** 0.5
            if norm < 1e-9:
                fq, fr, norm = 1.0, 0.0, 1.0
            fq, fr = fq / norm, fr / norm
            lq, lr = -fr, fq

            def key(pos, hq=hq, hr=hr, fq=fq, fr=fr, lq=lq, lr=lr):
                q, r = pos
                return ((q - hq) * fq + (r - hr) * fr, (q - hq) * lq + (r - hr) * lr)

            self.homes[colour] = [ix[c] for c in sorted(starts, key=key) if c in ix]

        # Legal grenade landing hexes, as the board itself defines them (so the
        # agent follows whichever placement rule the game is using).
        self.tokens = [tuple(t for t in range(n)
                             if board.can_place_grenade(cells[i], cells[t])) for i in range(n)]
        self._board = board
        self._gren = [None] * n
        self._gren_rows = None

    def gren_rows(self):
        """rows[cell][token] = hit probability for a unit standing on `cell`."""
        if self._gren_rows is None:
            rows = [[0.0] * self.n for _ in range(self.n)]
            for token in range(self.n):
                for cell, p in self.gren(token).items():
                    rows[cell][token] = p
            self._gren_rows = rows
        return self._gren_rows

    def gren(self, token):
        """{cell: (hit probability)} for a grenade landing on `token`."""
        table = self._gren[token]
        if table is None:
            table = {}
            board = self._board
            t = self.cells[token]
            for j in range(self.n):
                if self.dist[token][j] > 3:
                    continue
                c = self.cells[j]
                dice = sim.grenade_dice_for_target(t, c)
                if dice is None or board.grenade_wall_blocks(t, c):
                    continue
                cover = board.cover_between(t, c) is not None
                table[j] = P_COVER[dice] if cover else P_OPEN[dice]
            self._gren[token] = table
        return table


_BOARD_CACHE = {}


def compile_board(board):
    key = (frozenset(board.cells), frozenset(board.walls), frozenset(board.barrels),
           tuple(sorted(board.scoring_colors.items())),
           tuple(sorted((k, tuple(sorted(v))) for k, v in board.starting_spaces.items())))
    cb = _BOARD_CACHE.get(key)
    if cb is None:
        cb = _BOARD_CACHE[key] = CBoard(board)
    return cb


class Ctx:
    """Everything about a game that does not change during look-ahead."""

    def __init__(self, cb, colors, units_per_player, round_scoring, special_awards,
                 action_count, faster=False):
        self.cb = cb
        self.colors = list(colors)
        self.np = len(colors)
        self.upp = units_per_player
        self.nu = self.np * units_per_player
        self.owner = [u // units_per_player for u in range(self.nu)]
        self.units = [tuple(range(p * units_per_player, (p + 1) * units_per_player))
                      for p in range(self.np)]
        self.player_keys = tuple(str(color).casefold() for color in self.colors)
        self.unit_keys = tuple(
            (self.player_keys[u // units_per_player], u % units_per_player + 1)
            for u in range(self.nu)
        )
        self.enemies = [tuple(u for u in range(self.nu) if self.owner[u] != p)
                        for p in range(self.np)]
        # sched[round 1..8] = (green, blue, red) points; zeros beyond the game.
        self.sched = [(0, 0, 0)] * 12
        for r, awards in round_scoring.items():
            self.sched[int(r)] = tuple(int(awards.get(c, 0)) for c in COLOR_NAMES)
        self.special = {int(r): list(a) for r, a in special_awards.items()}
        self.action_count = action_count
        self.faster = faster
        self.cache = {}
        self.homes = [cb.homes.get(c, []) for c in self.colors]


class State:
    __slots__ = ("pos", "st", "ab", "occ", "at", "energy", "kill", "resp", "abt", "pts", "gk")

    def copy(self):
        s = State.__new__(State)
        s.pos = self.pos[:]
        s.st = self.st[:]
        s.ab = self.ab[:]
        s.occ = self.occ
        s.at = self.at[:]
        s.energy = self.energy[:]
        s.kill = self.kill[:]
        s.resp = self.resp[:]
        s.abt = self.abt[:]
        s.pts = self.pts[:]
        s.gk = self.gk[:]
        return s


def new_state(ctx, pos, st, ab, energy, kill, resp, abt, pts):
    s = State()
    s.pos = list(pos)
    s.st = list(st)
    s.ab = list(ab)
    s.energy = list(energy)
    s.kill = list(kill)
    s.resp = list(resp)
    s.abt = list(abt)
    s.pts = list(pts)
    s.gk = [0] * ctx.np  # opponents eliminated by grenade during look-ahead
    s.occ = 0
    s.at = [-1] * ctx.cb.n
    for u, p in enumerate(s.pos):
        if p >= 0:
            s.occ |= 1 << p
            s.at[p] = u
    return s


def state_from_game(game, ctx):
    pos, st, ab = [], [], []
    ix = ctx.cb.ix
    for p in game.players:
        ready = p.respawn_ready
        for u in sorted(p.units, key=lambda x: x.number):
            if u.alive and u.position is not None:
                pos.append(ix[u.position])
                st.append(ON_BOARD)
            else:
                pos.append(-1)
                st.append(READY if u in ready else DEAD)
            ab.append(ABILITY_ID.get(u.ability, 0))
    ps = game.players
    return new_state(ctx, pos, st, ab, [p.energy for p in ps], [p.kill_track for p in ps],
                     [p.respawn_track for p in ps], [p.ability_track for p in ps],
                     [p.points for p in ps])


def ctx_from_game(game):
    cb = compile_board(game.board)
    return Ctx(cb, [p.color for p in game.players], len(game.players[0].units),
               game.round_scoring, game.special_awards, game.action_count,
               bool(getattr(game, "faster_movement", False)))


# --------------------------------------------------------------------------
# rules
# --------------------------------------------------------------------------
def steps_for(ctx, s, u, card):
    steps = BASE_STEPS[card]
    if card == WALK and s.ab[u] == FAST:
        steps = 2
    if ctx.faster and card != STEP:
        steps += 1
    return steps


def move_options(ctx, s, u, card):
    """Destinations reachable by a legal full-length move (may be [start])."""
    cb = ctx.cb
    start = s.pos[u]
    steps = steps_for(ctx, s, u, card)
    occ = s.occ & ~(1 << start)
    if card == DIVE:
        best, out = 0, []
        for d in range(6):
            cur, length = start, 0
            while length < steps:
                nxt = cb.ray[cur][d]
                if nxt < 0 or (occ >> nxt) & 1:
                    break
                cur = nxt
                length += 1
            if length > best:
                best, out = length, [cur]
            elif length == best and length:
                out.append(cur)
        return out or [start]
    nb = cb.nb
    first = [a for a in nb[start] if not (occ >> a) & 1]
    if steps == 1 or not first:
        return first or [start]
    if steps == 2:
        out = []
        seen = 1 << start
        for a in first:
            for b in nb[a]:
                if not ((occ | seen) >> b) & 1:
                    seen |= 1 << b
                    out.append(b)
        return out or first
    # longer moves: depth-first over simple paths
    found = {}
    stack = [(start, 1 << start, 0)]
    best = 0
    while stack:
        cur, mask, depth = stack.pop()
        if depth > best:
            best, found = depth, {cur: 1}
        elif depth == best:
            found[cur] = 1
        if depth < steps:
            for nxt in nb[cur]:
                if not ((occ | mask) >> nxt) & 1:
                    stack.append((nxt, mask | (1 << nxt), depth + 1))
    return list(found)


def move_path(ctx, s, u, card, dest):
    """Concrete legal path (list of cell indices, start excluded) to `dest`."""
    cb = ctx.cb
    start = s.pos[u]
    if dest == start:
        return []
    steps = steps_for(ctx, s, u, card)
    occ = s.occ & ~(1 << start)
    if card == DIVE:
        for d in range(6):
            cur, path = start, []
            while len(path) < steps:
                nxt = cb.ray[cur][d]
                if nxt < 0 or (occ >> nxt) & 1:
                    break
                cur = nxt
                path.append(cur)
                if cur == dest:
                    break
            if path and path[-1] == dest:
                return path
        return []
    best = []
    stack = [(start, 1 << start, [])]
    while stack:
        cur, mask, path = stack.pop()
        if cur == dest and len(path) > len(best):
            best = path
            if len(best) == steps:
                return best
        if len(path) < steps:
            for nxt in cb.nb[cur]:
                if not ((occ | mask) >> nxt) & 1:
                    stack.append((nxt, mask | (1 << nxt), path + [nxt]))
    return best


def place(s, u, dest):
    old = s.pos[u]
    if old >= 0:
        s.occ &= ~(1 << old)
        s.at[old] = -1
    s.pos[u] = dest
    s.occ |= 1 << dest
    s.at[dest] = u


def move_energy(ctx, s, u, card):
    """Energy effects attached to taking a Move action (even if blocked)."""
    p = ctx.owner[u]
    if s.ab[u] == STAMINA and s.energy[p] < 32:
        s.energy[p] += 1
    if card == STEP:
        s.energy[p] = min(32, s.energy[p] + (2 if s.ab[u] == SMART else 1))


def shot_targets(ctx, s, u, rate, excluded=-1):
    """[(hit probability, target unit)] legal from the shooter's current cell."""
    cb = ctx.cb
    row = cb.line[s.pos[u]]
    occ = s.occ
    acc = 2 if s.ab[u] == ACCURACY else 0
    out = []
    pos = s.pos
    ab = s.ab
    for t in ctx.enemies[ctx.owner[u]]:
        c = pos[t]
        if c < 0 or t == excluded:
            continue
        ln = row[c]
        if ln is None or ln[0] & occ:
            continue
        cover = ln[2]
        a = ab[t]
        if a == SNEAKY and cover:
            continue
        dice = ln[1] * rate - acc + (2 if (a == DODGE and not cover) else 0)
        if dice < 0:
            dice = 0
        out.append((P_COVER[dice] if cover else P_OPEN[dice], t))
    return out


def kill(ctx, s, t, killer):
    """Eliminate unit t. `killer` is a player index; own-goals award nothing."""
    c = s.pos[t]
    s.occ &= ~(1 << c)
    s.at[c] = -1
    s.pos[t] = -1
    s.st[t] = DEAD
    o = ctx.owner[t]
    if s.ab[t]:
        s.ab[t] = 0
        if s.abt[o] > 0:
            s.abt[o] -= 1
    if killer != o and s.kill[killer] < 32:
        s.kill[killer] += 1
    if s.resp[o] > 0:
        s.resp[o] -= 1


def blast(ctx, s, token):
    """[(unit, hit probability)] for every living unit a grenade would roll on."""
    table = ctx.cb.gren(token)
    at = s.at
    out = []
    pos = s.pos
    for u in range(ctx.nu):
        c = pos[u]
        if c >= 0 and c in table:
            out.append((u, table[c]))
    return out


def gain_energy(ctx, s, u, amount):
    p = ctx.owner[u]
    s.energy[p] = min(32, s.energy[p] + amount + (1 if s.ab[u] == SMART else 0))


def gain_ability(ctx, s, u, ability):
    if s.ab[u] == ability:
        return
    had = s.ab[u] != 0
    s.ab[u] = ability
    p = ctx.owner[u]
    if not had:
        s.abt[p] = min(5, s.abt[p] + 1)


def rank_points(values, awards):
    """Points each player receives on one special track (ties split, floored)."""
    n = len(values)
    out = [0] * n
    for i in range(n):
        v = values[i]
        greater = tied = 0
        for w in values:
            if w > v:
                greater += 1
            elif w == v:
                tied += 1
        total = 0
        for r in range(greater, greater + tied):
            if r < len(awards):
                total += awards[r]
        out[i] = total // tied
    return out


def score_round(ctx, s, rnd):
    """Apply end-of-round scoring exactly as the engine does."""
    sched = ctx.sched[rnd]
    color = ctx.cb.color
    pos = s.pos
    owner = ctx.owner
    pts = s.pts
    for u in range(ctx.nu):
        c = pos[u]
        if c >= 0:
            k = color[c]
            if k >= 0:
                pts[owner[u]] += sched[k]
    awards = ctx.special.get(rnd)
    if awards:
        for track in (s.energy, s.kill, s.resp, s.abt):
            got = rank_points(track, awards)
            for p in range(ctx.np):
                pts[p] += got[p]
