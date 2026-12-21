"""
Paint Arena simulation mechanics v1.6 — corrected elimination, stamina, and respawn lifecycle

This version adds source-grounded action resolution to the v0.4 mechanics
foundation. The Keep board has a user-verified 115-space coordinate map, including all
54 extensions, 9 barrels, 30 starting spaces, 31 scoring spaces, and 12 corrected walls.

Rulebook pages used:
- p.3 setup
- pp.5-7 bidding, planning, execution
- pp.8-10 move, shoot, grenade, energy, abilities, respawn
- p.11 scoring and cleanup
- p.12 Keep layout
- p.15 card inventory

Confirmed user clarifications:
- Six-sided combat die: 1 NO, 2 BLOCKED, 3 BLANK.
- NO always misses; BLOCKED misses only when target is Behind Cover.
- 0-die shots automatically hit; Accuracy may reduce dice to zero.
- Grenade placement max distance is 4 hexes from thrower; card's "0" is origin.
- Grenade blast: 3 dice for target on/adjacent to token; 5 at one space between;
  7 at two spaces between; three spaces between is out of range.
- Keep setup: dashed teal edges are walls; teal K circles are barrels.
- Open bidding; outbid player must bid again; one player per slot.
- Scoring spaces score only when their color is designated that round.
- Respawned units return to a ready pool at cleanup and re-enter on their next assigned action.
- Ability count decreases immediately when an ability-bearing unit is eliminated.
- Stamina grants energy for taking a Move action, even if movement is blocked.
"""

from dataclasses import dataclass, field
from collections import Counter, deque
from typing import Dict, List, Optional, Tuple, Set, Iterable, Any
import random
import json
import math

Hex = Tuple[int, int]
Edge = Tuple[Hex, Hex]

DIE_FACES = ("NO", "BLOCKED", "BLOCKED", "BLANK", "BLANK", "BLANK")
HEX_DIRECTIONS: Tuple[Hex, ...] = (
    (1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)
)

PLAYER_ACTION_DECK = Counter({
    "REST": 1, "RUN": 1, "SHOOT": 2, "STEP": 1, "WALK": 2
})
STAND_IN_CARDS = Counter({"STAND_IN_1": 1, "STAND_IN_2": 1, "STAND_IN_3": 1})
BIDDING_DECK = Counter({
    "ABILITY_ACCURACY": 2, "ABILITY_DODGE": 2, "ABILITY_FAST": 2,
    "ABILITY_SMART": 2, "ABILITY_SNEAKY": 2, "ABILITY_STAMINA": 2,
    "DIVE": 4, "FLAG": 3, "GRENADE": 3, "MOVE_AND_SHOOT": 2,
    "QUICK_SHOT": 3, "RUN": 6, "SHOOT": 6, "SHOOT_AND_MOVE": 2,
    "STEP": 4, "THINK": 3,
})
GRENADE_MAX_PLACEMENT_DISTANCE = 4

def hex_add(a: Hex, b: Hex) -> Hex:
    return a[0] + b[0], a[1] + b[1]

def hex_distance(a: Hex, b: Hex) -> int:
    dq, dr = a[0] - b[0], a[1] - b[1]
    return (abs(dq) + abs(dr) + abs(dq + dr)) // 2

def hex_line(start: Hex, end: Hex) -> List[Hex]:
    """Return a deterministic shortest hex line, including both endpoints.

    Unlike shooting_line(), this supports all relative hex positions and is
    used for grenade wall checks. At exact edge/vertex ties, cube rounding
    selects one consistent adjacent path.
    """
    distance = hex_distance(start, end)
    if distance == 0:
        return [start]

    def cube_round(x: float, y: float, z: float) -> Hex:
        rx, ry, rz = round(x), round(y), round(z)
        dx, dy, dz = abs(rx - x), abs(ry - y), abs(rz - z)
        if dx > dy and dx > dz:
            rx = -ry - rz
        elif dy > dz:
            ry = -rx - rz
        else:
            rz = -rx - ry
        return int(rx), int(rz)

    aq, ar = start
    bq, br = end
    ax, az = aq, ar
    ay = -ax - az
    bx, bz = bq, br
    by = -bx - bz
    result = []
    for i in range(distance + 1):
        t = i / distance
        x = ax + (bx - ax) * t
        y = ay + (by - ay) * t
        z = az + (bz - az) * t
        result.append(cube_round(x, y, z))
    result[0], result[-1] = start, end
    return result


def edge_key(a: Hex, b: Hex) -> Edge:
    return (a, b) if a <= b else (b, a)

def neighbors(cell: Hex) -> List[Hex]:
    return [hex_add(cell, d) for d in HEX_DIRECTIONS]

@dataclass(frozen=True)
class RollResult:
    dice_rolled: int
    faces: Tuple[str, ...]
    hit: bool
    reason: str

def adjusted_shoot_dice(base_dice: int, accuracy: bool = False,
                        dodge: bool = False) -> int:
    return max(0, base_dice - (2 if accuracy else 0) + (2 if dodge else 0))

def resolve_shot(base_dice: int, *, behind_cover: bool = False,
                 accuracy: bool = False, dodge: bool = False,
                 rng: Optional[random.Random] = None) -> RollResult:
    rng = rng or random.Random()
    n = adjusted_shoot_dice(base_dice, accuracy, dodge)
    if n == 0:
        return RollResult(0, (), True, "zero dice: automatic hit")
    faces = tuple(rng.choice(DIE_FACES) for _ in range(n))
    if "NO" in faces:
        return RollResult(n, faces, False, "NO symbol rolled")
    if behind_cover and "BLOCKED" in faces:
        return RollResult(n, faces, False, "BLOCKED symbol rolled against cover")
    return RollResult(n, faces, True, "no applicable miss symbols rolled")

def grenade_spaces_between(token: Hex, target: Hex) -> int:
    """Adjacent or same hex = zero intervening spaces."""
    return max(0, hex_distance(token, target) - 1)

def grenade_dice_for_target(token: Hex, target: Hex) -> Optional[int]:
    between = grenade_spaces_between(token, target)
    return {0: 3, 1: 5, 2: 7}.get(between)

@dataclass
class Unit:
    owner: str
    number: int
    position: Optional[Hex]
    ability: Optional[str] = None
    alive: bool = True

@dataclass
class Player:
    name: str
    color: str
    energy: int = 5
    kill_track: int = 0
    respawn_track: int = 32
    ability_track: int = 0
    points: int = 0
    units: List[Unit] = field(default_factory=list)
    respawn_zone: List[Unit] = field(default_factory=list)
    respawn_ready: List[Unit] = field(default_factory=list)
    score_by_source: Counter = field(default_factory=Counter)

    def living_units(self) -> List[Unit]:
        return [u for u in self.units if u.alive and u.position is not None]

    def spend_energy(self, amount: int):
        if amount < 0 or amount > self.energy:
            raise ValueError("Insufficient energy")
        self.energy -= amount

    def gain_energy(self, amount: int, unit: Unit):
        # Smart: move energy cube one additional space for any Gain Energy action.
        self.energy = min(32, self.energy + amount + (1 if unit.ability == "SMART" else 0))

    def moved(self, unit: Unit):
        # Stamina: move energy cube one space for any Move action.
        if unit.ability == "STAMINA":
            self.energy = min(32, self.energy + 1)

    def score(self, amount: int, source: str):
        self.points += amount
        self.score_by_source[source] += amount

@dataclass
class HexBoard:
    cells: Set[Hex]
    walls: Set[Edge] = field(default_factory=set)
    barrels: Set[Hex] = field(default_factory=set)
    scoring_colors: Dict[Hex, str] = field(default_factory=dict)
    starting_spaces: Dict[str, Set[Hex]] = field(default_factory=dict)
    perimeter_walls: List[Tuple[Hex, int]] = field(default_factory=list)
    round_scoring: Dict[int, Dict[str, int]] = field(default_factory=dict)
    round_scoring_display: Dict[int, Dict[str, int]] = field(default_factory=dict)
    special_rounds: Set[int] = field(default_factory=set)
    recommended_players: Any = None
    symmetry: str = ""
    # Cache the geometric wall segments used by grenade line-of-sight checks.
    # The cache key tracks the wall set so edits to mutable board geometry
    # automatically invalidate the cached segments.
    _wall_segments_cache_key: Any = field(default=None, init=False, repr=False, compare=False)
    _wall_segments_cache: Tuple[Any, ...] = field(default_factory=tuple, init=False, repr=False, compare=False)
    # Cache exact wall-crossing answers for repeated grenade token/target rays.
    _ray_crosses_wall_cache_key: Any = field(default=None, init=False, repr=False, compare=False)
    _ray_crosses_wall_cache: Dict[Tuple[Hex, Hex], bool] = field(default_factory=dict, init=False, repr=False, compare=False)
    # Cache the board-edge ray test by ordered endpoint pair. Grenade candidate
    # evaluation revisits the same token/target rays many times during beam
    # search; the board-cell signature invalidates results if cells are edited.
    _ray_leaves_board_cache_key: Any = field(default=None, init=False, repr=False, compare=False)
    _ray_leaves_board_cache: Dict[Tuple[Hex, Hex], bool] = field(default_factory=dict, init=False, repr=False, compare=False)

    def has_wall_between(self, a: Hex, b: Hex) -> bool:
        if hex_distance(a, b) != 1:
            raise ValueError("Wall edge check requires adjacent hexes")
        return edge_key(a, b) in self.walls

    def can_step(self, a: Hex, b: Hex, occupied: Set[Hex]) -> bool:
        return (b in self.cells and b not in self.barrels and b not in occupied
                and hex_distance(a, b) == 1 and not self.has_wall_between(a, b))

    def move(self, unit: Unit, path: List[Hex], occupied: Set[Hex],
             max_steps: int, owner: Player) -> List[Hex]:
        """Execute as much of a proposed path as legally possible."""
        if not unit.alive or unit.position is None:
            return []
        current = unit.position
        moved = []
        visited = {current}
        for nxt in path[:max_steps]:
            if nxt in visited or not self.can_step(current, nxt, occupied):
                break
            current = nxt
            moved.append(nxt)
            visited.add(nxt)
        if moved:
            occupied.discard(unit.position)
            unit.position = current
            occupied.add(current)
        return moved

    def shooting_line(self, shooter: Hex, target: Hex) -> Optional[List[Hex]]:
        """Return straight-line cells for one of six exact axial directions."""
        distance = hex_distance(shooter, target)
        if distance == 0:
            return [shooter]
        dq, dr = target[0] - shooter[0], target[1] - shooter[1]
        if not (dq == 0 or dr == 0 or dq + dr == 0):
            return None
        step = (0 if dq == 0 else (1 if dq > 0 else -1),
                0 if dr == 0 else (1 if dr > 0 else -1))
        return [(shooter[0] + step[0] * i, shooter[1] + step[1] * i)
                for i in range(distance + 1)]

    def shot_blocked_by_wall_or_unit(self, line: List[Hex],
                                     occupied: Set[Hex]) -> bool:
        for a, b in zip(line, line[1:]):
            if a not in self.cells or b not in self.cells or self.has_wall_between(a, b):
                return True
        return any(cell in occupied for cell in line[1:-1])

    @staticmethod
    def _center(pos: Hex) -> Tuple[float, float]:
        q, r = pos
        return math.sqrt(3.0) * (q + r / 2.0), 1.5 * r

    @staticmethod
    def _segment_intersects(a, b, c, d, eps=1e-8) -> bool:
        """Whether two closed segments touch, cross, or overlap collinearly.

        A grenade ray is blocked even when it travels directly along a wall.
        Treating parallel segments as non-intersecting (or ignoring endpoint
        contact) incorrectly allowed rays to skim a wall edge.
        """
        def cross(u, v): return u[0] * v[1] - u[1] * v[0]
        def orient(p, q, r):
            return cross((q[0]-p[0], q[1]-p[1]),
                         (r[0]-p[0], r[1]-p[1]))
        def on_segment(p, q, r):
            return (min(p[0], r[0])-eps <= q[0] <= max(p[0], r[0])+eps
                    and min(p[1], r[1])-eps <= q[1] <= max(p[1], r[1])+eps)

        o1 = orient(a, b, c); o2 = orient(a, b, d)
        o3 = orient(c, d, a); o4 = orient(c, d, b)
        if (((o1 > eps and o2 < -eps) or (o1 < -eps and o2 > eps))
                and ((o3 > eps and o4 < -eps) or (o3 < -eps and o4 > eps))):
            return True
        if abs(o1) <= eps and on_segment(a, c, b): return True
        if abs(o2) <= eps and on_segment(a, d, b): return True
        if abs(o3) <= eps and on_segment(c, a, d): return True
        if abs(o4) <= eps and on_segment(c, b, d): return True
        return False

    def _shared_edge_segment(self, a: Hex, b: Hex):
        # Find the two common vertices of adjacent pointy-top hexes.
        def vertices(pos):
            cx, cy = self._center(pos)
            return [(round(cx + math.cos(math.radians(-30+60*i)), 7),
                     round(cy + math.sin(math.radians(-30+60*i)), 7)) for i in range(6)]
        common = sorted(set(vertices(a)) & set(vertices(b)))
        return (common[0], common[1]) if len(common) == 2 else None

    def _ray_crosses_wall(self, start: Hex, end: Hex) -> bool:
        # Wall geometry is static for normal planning. Computing each wall's
        # endpoint coordinates for every grenade candidate was a major hot
        # path, so build the segments once and reuse them.
        wall_key = frozenset(self.walls)
        if wall_key != self._wall_segments_cache_key:
            segments = []
            for c, d in wall_key:
                seg = self._shared_edge_segment(c, d)
                if seg:
                    segments.append(seg)
            self._wall_segments_cache = tuple(segments)
            self._wall_segments_cache_key = wall_key

        # Cache the exact Boolean result as well as the precomputed segments.
        # Grenade search repeatedly asks about the same ordered rays across
        # beam candidates; the wall set signature invalidates this cache on edits.
        if wall_key != self._ray_crosses_wall_cache_key:
            self._ray_crosses_wall_cache.clear()
            self._ray_crosses_wall_cache_key = wall_key
        ray_key = (start, end)
        if ray_key in self._ray_crosses_wall_cache:
            return self._ray_crosses_wall_cache[ray_key]
        a, b = self._center(start), self._center(end)
        result = any(self._segment_intersects(a, b, *segment)
                     for segment in self._wall_segments_cache)
        self._ray_crosses_wall_cache[ray_key] = result
        return result

    def _ray_leaves_board(self, start: Hex, end: Hex) -> bool:
        # Grenade evaluation asks the same geometric question repeatedly across
        # candidate plans. Cache the exact original result for each ordered ray.
        # Tracking the cell set preserves correctness if a board is reshaped.
        cells_key = frozenset(self.cells)
        if cells_key != self._ray_leaves_board_cache_key:
            self._ray_leaves_board_cache_key = cells_key
            self._ray_leaves_board_cache.clear()
        cache_key = (start, end)
        cached = self._ray_leaves_board_cache.get(cache_key)
        if cached is not None:
            return cached

        # Sample the actual center-to-center segment and cube-round each point.
        a, b = self._center(start), self._center(end)
        distance = math.dist(a, b)
        steps = max(2, int(distance * 40))
        for i in range(1, steps):
            t = i / steps; x = a[0] + (b[0]-a[0])*t; y = a[1] + (b[1]-a[1])*t
            qf = x / math.sqrt(3.0) - y / 3.0; rf = 2.0*y/3.0; sf = -qf-rf
            rq, rr, rs = round(qf), round(rf), round(sf)
            dq, dr, ds = abs(rq-qf), abs(rr-rf), abs(rs-sf)
            if dq > dr and dq > ds: rq = -rr-rs
            elif dr > ds: rr = -rq-rs
            else: rs = -rq-rr
            if (int(rq), int(rr)) not in self.cells:
                self._ray_leaves_board_cache[cache_key] = True
                return True
        self._ray_leaves_board_cache[cache_key] = False
        return False

    def cover_barrel(self, line: List[Hex]) -> Optional[Hex]:
        if len(line) < 2: return None
        return self.cover_between(line[0], line[-1])

    def cover_between(self, start: Hex, target: Hex) -> Optional[Hex]:
        # Cover follows the board's deterministic hex ray, not an infinitely
        # thin Cartesian centerline. A barrel in the intervening hex directly
        # adjacent to the target protects it, including at hex-edge tie angles.
        if hex_distance(start, target) < 2:
            return None
        line = hex_line(start, target)
        if len(line) < 3:
            return None
        candidate = line[-2]
        return candidate if candidate in self.barrels else None

    def behind_cover(self, line: List[Hex]) -> bool:
        return self.cover_barrel(line) is not None

    def grenade_wall_blocks(self, token: Hex, target: Hex) -> bool:
        """True when the geometric center-to-center ray crosses a wall or leaves the board."""
        return self._ray_crosses_wall(token, target) or self._ray_leaves_board(token, target)

    def grenade_reachable_positions(self, origin: Hex, max_steps: int = GRENADE_MAX_PLACEMENT_DISTANCE) -> Set[Hex]:
        """Return spaces reachable by a grenade along walkable board edges.

        Walls block travel between adjacent hexes and the board boundary
        cannot be crossed. Barrels do not block grenade travel.
        """
        if origin not in self.cells:
            return set()
        distances = {origin: 0}
        queue = deque([origin])
        while queue:
            current = queue.popleft()
            distance = distances[current]
            if distance >= max_steps:
                continue
            for direction in HEX_DIRECTIONS:
                nxt = hex_add(current, direction)
                if nxt not in self.cells or nxt in distances:
                    continue
                if self.has_wall_between(current, nxt):
                    continue
                distances[nxt] = distance + 1
                queue.append(nxt)
        return set(distances)

    def can_place_grenade(self, origin: Hex, token: Hex) -> bool:
        return token in self.grenade_reachable_positions(origin)

@dataclass
class ActionOutcome:
    action: str
    moved: List[Hex] = field(default_factory=list)
    shots: List[RollResult] = field(default_factory=list)
    killed: List[str] = field(default_factory=list)
    energy_gained: int = 0
    points_gained: int = 0
    notes: List[str] = field(default_factory=list)

def kill_unit(shooter: Player, target_owner: Player, target: Unit, *, award_kill: bool = True):
    """Eliminate a unit; remove its ability immediately and queue it for respawn."""
    if not target.alive or target.position is None:
        return
    target.alive = False
    target.position = None
    if target.ability is not None:
        target.ability = None
        target_owner.ability_track = max(0, target_owner.ability_track - 1)
    target_owner.respawn_zone.append(target)
    if award_kill:
        shooter.kill_track = min(32, shooter.kill_track + 1)
    target_owner.respawn_track = max(0, target_owner.respawn_track - 1)

def resolve_shoot(board: HexBoard, shooter_player: Player, shooter: Unit,
                  target_player: Player, target: Unit, occupied: Set[Hex],
                  *, dice_per_open_space: int = 1,
                  rng: Optional[random.Random] = None) -> Tuple[RollResult, bool]:
    if not shooter.alive or shooter.position is None or not target.alive or target.position is None:
        raise ValueError("Both units must be on the board")
    if shooter.owner == target.owner:
        raise ValueError("Cannot target your own unit")
    line = board.shooting_line(shooter.position, target.position)
    if line is None:
        raise ValueError("Target is not in a direct line")
    if board.shot_blocked_by_wall_or_unit(line, occupied):
        raise ValueError("Shot is blocked by a wall or intervening unit")
    cover = board.behind_cover(line)
    if target.ability == "SNEAKY" and cover:
        raise ValueError("Sneaky unit behind cover cannot be targeted by Shoot")
    spaces_between = max(0, len(line) - 2)
    base_dice = spaces_between * dice_per_open_space
    result = resolve_shot(
        base_dice,
        behind_cover=cover,
        accuracy=shooter.ability == "ACCURACY",
        dodge=(target.ability == "DODGE" and not cover),
        rng=rng,
    )
    if result.hit:
        kill_unit(shooter_player, target_player, target)
        return result, True
    return result, False

def resolve_grenade(board: HexBoard, thrower_player: Player, thrower: Unit,
                    token: Hex, players: Dict[str, Player], occupied: Set[Hex],
                    rng: Optional[random.Random] = None) -> Dict[str, RollResult]:
    if thrower.position is None or not board.can_place_grenade(thrower.position, token):
        raise ValueError("Grenade token must be on the board within 4 spaces of the thrower")
    rng = rng or random.Random()
    results = {}
    # Iterate all units; the thrower and friendly units are not exempt.
    for player in players.values():
        for unit in list(player.living_units()):
            if unit.position is None:
                continue
            dice = grenade_dice_for_target(token, unit.position)
            if dice is None:
                continue
            if board.grenade_wall_blocks(token, unit.position):
                continue
            # Grenades can affect units in any direction; use the straight
            # center-to-center hex ray for cover as well as wall checks.
            line = hex_line(token, unit.position)
            cover = board.cover_between(token, unit.position) is not None
            result = resolve_shot(dice, behind_cover=cover, rng=rng)
            results[f"{player.name}:{unit.number}"] = result
            if result.hit:
                # The grenade thrower gains kill-track progress for every unit
                # eliminated except their own unit. Friendly fire still counts.
                kill_unit(thrower_player, player, unit,
                          award_kill=(unit.owner != thrower_player.name))
    return results

def resolve_move_card(board: HexBoard, owner: Player, unit: Unit,
                      card: str, path: List[Hex], occupied: Set[Hex], *, faster_movement: bool = False) -> ActionOutcome:
    distance = {
        "WALK": 2 if unit.ability == "FAST" else 1,
        "RUN": 2, "DIVE": 3, "STEP": 1, "STEP_PLAYER": 1,
        "MOVE_AND_SHOOT": 1, "SHOOT_AND_MOVE": 1,
    }.get(card, 0)
    if card == "DIVE" and len(path) > 1:
        direction = (path[0][0] - unit.position[0], path[0][1] - unit.position[1])
        if any((b[0] - a[0], b[1] - a[1]) != direction
               for a, b in zip(path, path[1:])):
            raise ValueError("Dive movement must follow one straight direction")
    if faster_movement and card in ("WALK", "RUN", "DIVE", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE"):
        distance += 1
    moved = board.move(unit, path, occupied, distance, owner) if distance else []
    outcome = ActionOutcome(card, moved=moved)
    if card in ("WALK", "RUN", "DIVE", "STEP", "STEP_PLAYER", "MOVE_AND_SHOOT", "SHOOT_AND_MOVE"):
        # Stamina triggers when a Move action is taken, even if blocked or no
        # spaces are traversed; distance moved is irrelevant.
        if unit.ability == "STAMINA":
            before_stamina = owner.energy
            owner.energy = min(32, owner.energy + 1)
            outcome.energy_gained += owner.energy - before_stamina
    if card in ("STEP", "STEP_PLAYER"):
        before = owner.energy
        owner.gain_energy(1, unit)
        outcome.energy_gained += owner.energy - before
    return outcome

def resolve_gain_energy(owner: Player, unit: Unit, amount: int, action: str) -> ActionOutcome:
    before = owner.energy
    owner.gain_energy(amount, unit)
    return ActionOutcome(action, energy_gained=owner.energy-before)

def resolve_flag(owner: Player) -> ActionOutcome:
    owner.score(2, "FLAG")
    return ActionOutcome("FLAG", points_gained=2)

def score_scoring_spaces(players: List[Player], board: HexBoard,
                         active_colors: Set[str], points_by_color: Dict[str, int]):
    for player in players:
        for unit in player.living_units():
            color = board.scoring_colors.get(unit.position)
            if color in active_colors:
                player.score(points_by_color.get(color, 0), f"{color}_scoring_space")

def score_special_tracks(players: List[Player], rank_awards: List[int]):
    """Score each of the four tracks independently, highest printed value first.

    Tied players split the sum of the award positions they occupy; fractions
    are discarded. The respawn track is also ranked by its printed number, so
    remaining nearer its starting/top value is advantageous.
    """
    tracks = {
        "energy": lambda p: p.energy,
        "kill": lambda p: p.kill_track,
        "respawn": lambda p: p.respawn_track,
        "ability": lambda p: p.ability_track,
    }
    for track_name, value in tracks.items():
        groups = {}
        for player in players:
            groups.setdefault(value(player), []).append(player)
        ordered_values = sorted(groups, reverse=True)
        rank = 0
        for track_value in ordered_values:
            tied = groups[track_value]
            occupied_ranks = range(rank, rank + len(tied))
            points = sum(rank_awards[r] if r < len(rank_awards) else 0
                         for r in occupied_ranks) // len(tied)
            if points:
                for player in tied:
                    player.score(points, f"special_{track_name}")
            rank += len(tied)

def return_from_respawn(player: Player, board: HexBoard, occupied: Set[Hex]):
    """At cleanup, move this round's eliminated units to the owner's ready pool.

    They remain off-board until an action assigned to that unit is executed.
    """
    returned = list(player.respawn_zone)
    for unit in returned:
        unit.position = None
        unit.alive = True
        if unit not in player.respawn_ready:
            player.respawn_ready.append(unit)
        player.respawn_zone.remove(unit)
    return returned

def initial_starting_positions(board: HexBoard, color: str, unit_count: int) -> List[Hex]:
    """Return evenly spaced home positions for a team's initial deployment.

    Unit numbering follows the established home-relative ordering. This helper
    is only for initial setup; respawning continues to use owner-selected spaces.
    """
    start_count = 5
    index_patterns = {
        1: [2],
        2: [0, 4],
        3: [0, 2, 4],
        4: [0, 1, 3, 4],
        5: [0, 1, 2, 3, 4],
    }
    if unit_count not in index_patterns:
        raise ValueError("Initial deployment requires between 1 and 5 units.")
    starts = board.starting_spaces.get(color, set())
    if len(starts) < start_count:
        raise ValueError(f"{color.title()} must have five starting spaces.")
    hq = sum(q for q, _ in starts) / len(starts)
    hr = sum(r for _, r in starts) / len(starts)
    fq, fr = -hq, -hr
    norm = (fq * fq + fr * fr) ** 0.5
    if norm < 1e-9:
        fq, fr, norm = 1.0, 0.0, 1.0
    fq, fr = fq / norm, fr / norm
    lq, lr = -fr, fq
    ordered = sorted(
        starts,
        key=lambda pos: (
            (pos[0] - hq) * fq + (pos[1] - hr) * fr,
            (pos[0] - hq) * lq + (pos[1] - hr) * lr,
        ),
    )
    return [ordered[i] for i in index_patterns[unit_count]]


def place_respawned_unit(
    player: Player, unit: Unit, board: HexBoard, occupied: Set[Hex],
    chosen_position: Optional[Hex] = None,
):
    """Place a ready unit on a vacant starting space chosen by its owner.

    If no explicit choice is supplied (for autonomous agents/legacy callers),
    use the first available home space in the established deterministic order.
    """
    if unit not in player.respawn_ready:
        return False
    starts = board.starting_spaces.get(player.color, set())
    if not starts:
        return False
    available = starts - occupied
    if not available:
        return False
    if chosen_position is not None:
        chosen_position = tuple(chosen_position)
        if chosen_position not in starts or chosen_position not in available:
            return False
        destination = chosen_position
    else:
        hq = sum(x for x, _ in starts) / len(starts)
        hr = sum(y for _, y in starts) / len(starts)
        fq, fr = -hq, -hr
        norm = (fq * fq + fr * fr) ** 0.5
        if norm < 1e-9:
            fq, fr, norm = 1.0, 0.0, 1.0
        fq, fr = fq / norm, fr / norm
        lq, lr = -fr, fq
        def home_key(pos):
            q, r = pos
            return ((q-hq)*fq + (r-hr)*fr, (q-hq)*lq + (r-hr)*lr)
        destination = sorted(available, key=home_key)[0]
    unit.position = destination
    unit.alive = True
    player.respawn_ready.remove(unit)
    occupied.add(unit.position)
    return True

def validate_decks():
    assert sum(PLAYER_ACTION_DECK.values()) == 7
    assert sum(STAND_IN_CARDS.values()) == 3
    assert sum(PLAYER_ACTION_DECK.values()) + sum(STAND_IN_CARDS.values()) == 10
    assert sum(BIDDING_DECK.values()) == 48

def run_smoke_tests():
    class FixedRng:
        def __init__(self, faces): self.faces = iter(faces)
        def choice(self, _): return next(self.faces)

    assert adjusted_shoot_dice(1, accuracy=True) == 0
    assert adjusted_shoot_dice(1, dodge=True) == 3
    assert resolve_shot(0).hit
    assert resolve_shot(1, rng=FixedRng(["NO"])).hit is False
    assert resolve_shot(1, behind_cover=True, rng=FixedRng(["BLOCKED"])).hit is False
    assert resolve_shot(1, behind_cover=False, rng=FixedRng(["BLOCKED"])).hit is True
    assert grenade_spaces_between((0,0),(1,0)) == 0
    assert grenade_dice_for_target((0,0),(1,0)) == 3
    assert grenade_dice_for_target((0,0),(2,0)) == 5
    assert grenade_dice_for_target((0,0),(3,0)) == 7
    assert grenade_dice_for_target((0,0),(4,0)) is None

    board = HexBoard(cells={(q,0) for q in range(6)} | {(q,1) for q in range(6)})
    board.walls.add(edge_key((1,0),(2,0)))
    assert not board.can_step((1,0),(2,0), set())
    assert board.can_place_grenade((0,0),(4,0))
    assert not board.can_place_grenade((0,0),(5,0))
    # Grenade range follows walkable edges: walls block, routes may go around,
    # board edges cannot be crossed, and barrels remain traversable.
    blocked_lane = HexBoard(cells={(q,0) for q in range(6)},
                            walls={edge_key((1,0),(2,0))})
    assert not blocked_lane.can_place_grenade((0,0),(4,0))
    detour_board = HexBoard(
        cells={(0,0),(1,0),(2,0),(0,1),(1,1),(2,1)},
        walls={edge_key((0,0),(1,0))}
    )
    assert detour_board.can_place_grenade((0,0),(2,0))
    barrel_lane = HexBoard(cells={(q,0) for q in range(6)}, barrels={(2,0)})
    assert barrel_lane.can_place_grenade((0,0),(4,0))
    assert not blocked_lane.can_place_grenade((0,0),(5,0))
    # Arbitrary-direction grenade lines are now checked, not silently ignored.
    diagonal_line = hex_line((0,0),(2,-1))
    assert diagonal_line[0] == (0,0) and diagonal_line[-1] == (2,-1)
    assert all(hex_distance(a,b) == 1 for a,b in zip(diagonal_line, diagonal_line[1:]))
    diagonal_board = HexBoard(
        cells=set(diagonal_line),
        walls={edge_key(diagonal_line[0], diagonal_line[1])}
    )
    assert diagonal_board.grenade_wall_blocks((0,0),(2,-1))

    # Initial deployment spreads units symmetrically across five home spaces.
    starts = {(-2,0), (-1,0), (0,0), (1,0), (2,0)}
    start_board = HexBoard(cells=set(starts), starting_spaces={"blue": starts})
    assert initial_starting_positions(start_board, "blue", 5) == [
        (-2,0), (-1,0), (0,0), (1,0), (2,0)]
    assert initial_starting_positions(start_board, "blue", 4) == [
        (-2,0), (-1,0), (1,0), (2,0)]
    assert initial_starting_positions(start_board, "blue", 3) == [
        (-2,0), (0,0), (2,0)]
    assert initial_starting_positions(start_board, "blue", 2) == [
        (-2,0), (2,0)]
    assert initial_starting_positions(start_board, "blue", 1) == [(0,0)]

    # Verify cover, Dodge, Accuracy, kill and respawn bookkeeping.
    p1, p2 = Player("A","blue"), Player("B","green")
    shooter = Unit("A",1,(0,0),"ACCURACY")
    target = Unit("B",1,(2,0),None)
    p1.units.append(shooter); p2.units.append(target)
    board2 = HexBoard(cells={(0,0),(1,0),(2,0)}, barrels=set())
    occupied={(0,0),(2,0)}
    # 1 intervening space; Accuracy reduces 1 die to 0; zero dice auto-hits.
    roll, killed = resolve_shoot(board2,p1,shooter,p2,target,occupied,rng=FixedRng([]))
    assert killed and roll.dice_rolled == 0
    assert p1.kill_track == 1 and p2.respawn_track == 31
    validate_decks()
    return "v0.6 action-resolution and hex-line smoke tests passed"

if __name__ == "__main__":
    print(run_smoke_tests())
    print("Bidding deck:", sum(BIDDING_DECK.values()))
    print("Player planning set:", sum(PLAYER_ACTION_DECK.values()) + sum(STAND_IN_CARDS.values()))


# ---------------------------------------------------------------------------
# Board-layout serialization and validation (v0.7)
# ---------------------------------------------------------------------------

@dataclass
class BoardLayout:
    """
    Data-only board definition. Coordinates are axial hex coordinates.
    A board is not considered ready for simulation until its playable cells,
    starts, scoring spaces, walls, and barrels have been transcribed and
    validated against the complete reference image.
    """
    name: str
    cells: Set[Hex] = field(default_factory=set)
    walls: Set[Edge] = field(default_factory=set)
    barrels: Set[Hex] = field(default_factory=set)
    starting_spaces: Dict[str, Set[Hex]] = field(default_factory=dict)
    scoring_colors: Dict[Hex, str] = field(default_factory=dict)
    source_reference: str = ""
    perimeter_walls: List[Tuple[Hex, int]] = field(default_factory=list)
    round_scoring: Dict[int, Dict[str, int]] = field(default_factory=dict)
    round_scoring_display: Dict[int, Dict[str, int]] = field(default_factory=dict)
    special_rounds: Set[int] = field(default_factory=set)
    recommended_players: Any = None
    symmetry: str = ""

    def validate(self) -> List[str]:
        errors = []
        if not self.name.strip():
            errors.append("Board name is required")
        if not self.cells:
            errors.append("Board has no playable hexes")
        for edge in self.walls:
            a, b = edge
            if a not in self.cells or b not in self.cells:
                errors.append(f"Wall endpoint outside board: {edge}")
            elif hex_distance(a, b) != 1:
                errors.append(f"Wall does not connect adjacent hexes: {edge}")
        for cell, edge_index in self.perimeter_walls:
            if cell not in self.cells:
                errors.append(f"Perimeter wall cell outside board: {cell}")
            if not 0 <= int(edge_index) < 6:
                errors.append(f"Invalid perimeter edge index on {cell}: {edge_index}")
        for barrel in self.barrels:
            if barrel not in self.cells:
                errors.append(f"Barrel outside playable board: {barrel}")
        for color, spaces in self.starting_spaces.items():
            for cell in spaces:
                if cell not in self.cells:
                    errors.append(f"{color} starting space outside board: {cell}")
        for cell, color in self.scoring_colors.items():
            if cell not in self.cells:
                errors.append(f"Scoring space outside board: {cell}")
            if not color:
                errors.append(f"Scoring space has no color: {cell}")
        return errors

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "source_reference": self.source_reference,
            "cells": [list(c) for c in sorted(self.cells)],
            "walls": [[list(a), list(b)] for a, b in sorted(self.walls)],
            "barrels": [list(c) for c in sorted(self.barrels)],
            "starting_spaces": {
                color: [list(c) for c in sorted(spaces)]
                for color, spaces in self.starting_spaces.items()
            },
            "scoring_colors": [
                {"cell": list(cell), "color": color}
                for cell, color in sorted(self.scoring_colors.items())
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BoardLayout":
        return cls(
            name=data["name"],
            source_reference=data.get("source_reference", ""),
            cells={tuple(c) for c in data.get("cells", [])},
            walls={edge_key(tuple(a), tuple(b)) for a, b in data.get("walls", [])},
            barrels={tuple(c) for c in data.get("barrels", [])},
            starting_spaces={
                color: {tuple(c) for c in cells}
                for color, cells in data.get("starting_spaces", {}).items()
            },
            scoring_colors={
                tuple(item["cell"]): item["color"]
                for item in data.get("scoring_colors", [])
            },
        )

    def to_hex_board(self) -> HexBoard:
        errors = self.validate()
        if errors:
            raise ValueError("Invalid board layout: " + "; ".join(errors))
        return HexBoard(
            cells=set(self.cells),
            walls=set(self.walls),
            barrels=set(self.barrels),
            scoring_colors=dict(self.scoring_colors),
            starting_spaces={k: set(v) for k, v in self.starting_spaces.items()},
        )


def make_empty_keep_template() -> BoardLayout:
    """Return an intentionally empty Keep template, not a playable map."""
    return BoardLayout(
        name="Keep",
        source_reference="User's complete annotated Keep board image",
    )


def save_board_layout(layout: BoardLayout, path: str):
    """Write a board definition as portable JSON."""
    errors = layout.validate()
    if errors:
        raise ValueError("Cannot save invalid layout: " + "; ".join(errors))
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(layout.to_dict(), handle, indent=2)


def load_board_layout(path: str) -> BoardLayout:
    """Load and validate a board definition from JSON."""
    with open(path, encoding="utf-8") as handle:
        layout = BoardLayout.from_dict(json.load(handle))
    errors = layout.validate()
    if errors:
        raise ValueError("Invalid board file: " + "; ".join(errors))
    return layout


def run_board_layout_tests():
    layout = BoardLayout(
        name="Test Layout",
        cells={(0,0), (1,0), (2,0)},
        walls={edge_key((0,0),(1,0))},
        barrels={(2,0)},
        starting_spaces={"blue": {(0,0)}},
        scoring_colors={(1,0): "green"},
    )
    assert layout.validate() == []
    restored = BoardLayout.from_dict(layout.to_dict())
    assert restored.cells == layout.cells
    assert restored.walls == layout.walls
    assert restored.barrels == layout.barrels
    assert restored.starting_spaces == layout.starting_spaces
    assert restored.scoring_colors == layout.scoring_colors

    invalid = BoardLayout(name="Bad", cells={(0,0)}, walls={edge_key((0,0),(1,0))})
    assert invalid.validate()

    empty_keep = make_empty_keep_template()
    assert empty_keep.name == "Keep"
    assert "no playable hexes" in empty_keep.validate()[0]
    return "v0.7 board-layout validation tests passed"

if __name__ == "__main__":
    print(run_board_layout_tests())


# ---------------------------------------------------------------------------
# Keep coordinate calibration helpers (v0.8)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class HexGridCalibration:
    """Map axial hex coordinates to image pixels for board transcription."""
    origin_x: float
    origin_y: float
    q_dx: float
    q_dy: float
    r_dx: float
    r_dy: float

    def to_pixel(self, cell: Hex) -> Tuple[float, float]:
        q, r = cell
        return (
            self.origin_x + self.q_dx*q + self.r_dx*r,
            self.origin_y + self.q_dy*q + self.r_dy*r,
        )

    def from_pixel(self, x: float, y: float) -> Tuple[int, int]:
        """Estimate nearest axial coordinate by searching nearby lattice cells."""
        dx, dy = x-self.origin_x, y-self.origin_y
        # For the calibrated basis: dx = 125(q+r), dy = 72.5(q-r).
        a = dx / self.q_dx
        b = dy / self.q_dy
        q_est = round((a+b) / 2)
        r_est = round((a-b) / 2)
        best = None
        for q in range(q_est-2, q_est+3):
            for r in range(r_est-2, r_est+3):
                px, py = self.to_pixel((q,r))
                error = (px-x)**2 + (py-y)**2
                if best is None or error < best[0]:
                    best = (error, q, r)
        return best[1], best[2]



KEEP_IMAGE_CALIBRATION = HexGridCalibration(
    origin_x=137.0, origin_y=345.0,
    q_dx=125.0, q_dy=72.5,
    r_dx=125.0, r_dy=-72.5,
)


def validate_hex_grid_calibration(calibration: HexGridCalibration):
    """Round-trip and neighbor-spacing sanity checks for the calibrated grid."""
    for cell in [(-2,0), (0,0), (3,4), (8,12), (-1,18)]:
        x, y = calibration.to_pixel(cell)
        assert calibration.from_pixel(x,y) == cell
    origin = calibration.to_pixel((0,0))
    for direction in HEX_DIRECTIONS:
        neighbor = calibration.to_pixel(direction)
        distance = ((neighbor[0]-origin[0])**2 +
                    (neighbor[1]-origin[1])**2)**0.5
        assert 143.0 <= distance <= 146.0
    return "v0.8 Keep grid calibration tests passed"

if __name__ == "__main__":
    print(validate_hex_grid_calibration(KEEP_IMAGE_CALIBRATION))


# ---------------------------------------------------------------------------
# Keep-specific authoritative inventory checks (v0.9)
# ---------------------------------------------------------------------------

KEEP_REQUIRED_COUNTS = {
    "spaces": 115,
    "starting_spaces": 30,
    "blue_scoring_spaces": 12,
    "green_scoring_spaces": 12,
    "red_scoring_spaces": 7,
    "barrels": 9,
    "walls": 12,
    "wall_edges": 36,
}

@dataclass
class KeepWall:
    """One wall made of exactly three connected hex edges."""
    edges: List[Edge]

    def validate(self) -> List[str]:
        errors = []
        if len(self.edges) != 3:
            errors.append(f"Wall must contain exactly 3 edges, found {len(self.edges)}")
            return errors
        normalized = [edge_key(a, b) for a, b in self.edges]
        if len(set(normalized)) != 3:
            errors.append("Wall repeats one or more edge segments")
        for a, b in normalized:
            if hex_distance(a, b) != 1:
                errors.append(f"Wall segment is not a single hex edge: {(a,b)}")
        # A 3-edge wall is one continuous chain: each edge touches the next.
        for i in range(2):
            if not (set(normalized[i]) & set(normalized[i+1])):
                errors.append("Wall's three edges are not a connected chain")
        # Consecutive edges must turn; a straight 3-edge run is not a zigzag.
        if len(normalized) == 3:
            shared1 = set(normalized[0]) & set(normalized[1])
            shared2 = set(normalized[1]) & set(normalized[2])
            if shared1 and shared2:
                pivot1 = next(iter(shared1))
                pivot2 = next(iter(shared2))
                ends1 = set(normalized[0]) | set(normalized[1])
                ends2 = set(normalized[1]) | set(normalized[2])
                a = next((p for p in ends1 if p != pivot1 and p in normalized[0]), None)
                b = next((p for p in ends2 if p != pivot2 and p in normalized[2]), None)
                if a is not None and b is not None:
                    # Three collinear consecutive edges are a straight wall,
                    # not the required zigzag.
                    if a[0] - pivot1[0] == pivot2[0] - pivot1[0] == b[0] - pivot2[0] and \
                       a[1] - pivot1[1] == pivot2[1] - pivot1[1] == b[1] - pivot2[1]:
                        errors.append("Wall is straight, not a zigzag")
        return errors


def validate_keep_inventory(layout: BoardLayout,
                            walls: List[KeepWall]) -> List[str]:
    """Validate the user-specified Keep counts; does not infer missing cells."""
    errors = []
    errors.extend(layout.validate())
    if len(layout.cells) != KEEP_REQUIRED_COUNTS["spaces"]:
        errors.append(f"Expected 115 spaces; found {len(layout.cells)}")
    total_starts = sum(len(v) for v in layout.starting_spaces.values())
    if total_starts != KEEP_REQUIRED_COUNTS["starting_spaces"]:
        errors.append(f"Expected 30 starting spaces; found {total_starts}")
    for color in ("blue", "green", "red"):
        actual = sum(1 for c in layout.scoring_colors.values()
                     if c.lower() == color)
        expected = KEEP_REQUIRED_COUNTS[f"{color}_scoring_spaces"]
        if actual != expected:
            errors.append(f"Expected {expected} {color} scoring spaces; found {actual}")
    if len(layout.barrels) != KEEP_REQUIRED_COUNTS["barrels"]:
        errors.append(f"Expected 9 barrels; found {len(layout.barrels)}")
    if len(walls) != KEEP_REQUIRED_COUNTS["walls"]:
        errors.append(f"Expected 12 walls; found {len(walls)}")
    for i, wall in enumerate(walls, start=1):
        errors.extend([f"Wall {i}: {msg}" for msg in wall.validate()])
    wall_edge_count = sum(len(w.edges) for w in walls)
    if wall_edge_count != KEEP_REQUIRED_COUNTS["wall_edges"]:
        errors.append(f"Expected 36 wall-edge segments; found {wall_edge_count}")
    # Barrels are deliberately not required to be disjoint from scoring spaces.
    return errors


if __name__ == "__main__":
    # Validate a deliberately incomplete template: it must report missing
    # transcription data rather than falsely declaring the board complete.
    _empty_keep = BoardLayout(name="Keep")
    _empty_result = validate_keep_inventory(_empty_keep, [])
    assert any("Expected 115 spaces" in e for e in _empty_result)
    assert any("Expected 9 barrels" in e for e in _empty_result)
    print("v0.9 strict Keep inventory validator tests passed")




KEEP_AXIAL_DIRECTIONS=((1,0),(0,1),(-1,1),(-1,0),(0,-1),(1,-1))
def _keep_rotate60(cell):
    q,r=cell
    return (-r,q+r)
def _keep_neighbors(cell):
    q,r=cell
    return {(q+dq,r+dr) for dq,dr in KEEP_AXIAL_DIRECTIONS}

def build_keep_geometry():
    """Build 61 central hex spaces plus six extensions, each arranged 4+5."""
    radius=4
    central={(q,r) for q in range(-radius,radius+1)
             for r in range(-radius,radius+1)
             if max(abs(q),abs(r),abs(q+r))<=radius}
    boundary=[(-4,0),(-3,-1),(-2,-2),(-1,-3),(0,-4)]
    extensions={}
    patterns=[{0},{0,1},{1,2},{2,3},{3}]
    for side in range(6):
        inner=[]
        for a,b in zip(boundary,boundary[1:]):
            common=(_keep_neighbors(a)&_keep_neighbors(b))-central
            if len(common)!=1:
                raise ValueError("Cannot determine inner extension row")
            inner.append(next(iter(common)))
        groups=[]
        for pattern in patterns:
            candidates=[]
            for q in range(-12,13):
                for r in range(-12,13):
                    cell=(q,r)
                    if cell in central or cell in inner: continue
                    touches={i for i,p in enumerate(inner) if cell in _keep_neighbors(p)}
                    if touches==pattern: candidates.append(cell)
            groups.append(candidates)
        outer=None
        import itertools
        for combo in itertools.product(*groups):
            if all(combo[i+1] in _keep_neighbors(combo[i]) for i in range(4)):
                outer=list(combo)
                break
        if outer is None:
            raise ValueError("Cannot construct connected 5-space outer row")
        extensions[f"side_{side+1}"]={"inner":set(inner),"outer":set(outer)}
        boundary=[_keep_rotate60(c) for c in boundary]
    cells=set(central)
    for extension in extensions.values():
        ext=extension["inner"]|extension["outer"]
        if len(ext)!=9 or cells&ext:
            raise ValueError("Invalid or overlapping 4+5 extension")
        cells|=ext
    if len(cells)!=115:
        raise ValueError("Keep board must contain exactly 115 spaces")
    seen=set(); todo=[next(iter(cells))]
    while todo:
        cell=todo.pop()
        if cell in seen: continue
        seen.add(cell); todo.extend((_keep_neighbors(cell)&cells)-seen)
    if len(seen)!=115:
        raise ValueError("Keep board is disconnected")
    return {"name":"Keep","cells":cells,"central_cells":central,
            "extensions":extensions}

def keep_geometry_summary():
    g=build_keep_geometry()
    return {"total_spaces":len(g["cells"]),
      "central_spaces":len(g["central_cells"]),
      "extension_spaces":sum(len(v["inner"]|v["outer"]) for v in g["extensions"].values()),
      "spaces_per_extension":{k:len(v["inner"]|v["outer"]) for k,v in g["extensions"].items()},
      "inner_row_spaces_per_extension":{k:len(v["inner"]) for k,v in g["extensions"].items()},
      "outer_row_spaces_per_extension":{k:len(v["outer"]) for k,v in g["extensions"].items()},
      "all_spaces_ordinary":True}

if __name__=="__main__":
    s=keep_geometry_summary()
    assert s["total_spaces"]==115 and s["central_spaces"]==61 and s["extension_spaces"]==54
    assert set(s["inner_row_spaces_per_extension"].values())=={4}
    assert set(s["outer_row_spaces_per_extension"].values())=={5}
    print("v1.1 corrected Keep geometry tests passed:",s)


# ---------------------------------------------------------------------------
# Keep setup transcription v1.3 — user-corrected walls
# ---------------------------------------------------------------------------
KEEP_CELL_ID_TO_COORD = {
    "H001": (0, -4),
    "H002": (1, -4),
    "H003": (2, -4),
    "H004": (3, -4),
    "H005": (4, -4),
    "H006": (-1, -3),
    "H007": (0, -3),
    "H008": (1, -3),
    "H009": (2, -3),
    "H010": (3, -3),
    "H011": (4, -3),
    "H012": (-2, -2),
    "H013": (-1, -2),
    "H014": (0, -2),
    "H015": (1, -2),
    "H016": (2, -2),
    "H017": (3, -2),
    "H018": (4, -2),
    "H019": (-3, -1),
    "H020": (-2, -1),
    "H021": (-1, -1),
    "H022": (0, -1),
    "H023": (1, -1),
    "H024": (2, -1),
    "H025": (3, -1),
    "H026": (4, -1),
    "H027": (-4, 0),
    "H028": (-3, 0),
    "H029": (-2, 0),
    "H030": (-1, 0),
    "H031": (0, 0),
    "H032": (1, 0),
    "H033": (2, 0),
    "H034": (3, 0),
    "H035": (4, 0),
    "H036": (-4, 1),
    "H037": (-3, 1),
    "H038": (-2, 1),
    "H039": (-1, 1),
    "H040": (0, 1),
    "H041": (1, 1),
    "H042": (2, 1),
    "H043": (3, 1),
    "H044": (-4, 2),
    "H045": (-3, 2),
    "H046": (-2, 2),
    "H047": (-1, 2),
    "H048": (0, 2),
    "H049": (1, 2),
    "H050": (2, 2),
    "H051": (-4, 3),
    "H052": (-3, 3),
    "H053": (-2, 3),
    "H054": (-1, 3),
    "H055": (0, 3),
    "H056": (1, 3),
    "H057": (-4, 4),
    "H058": (-3, 4),
    "H059": (-2, 4),
    "H060": (-1, 4),
    "H061": (0, 4),
    "H062": (1, -5),
    "H063": (2, -5),
    "H064": (3, -5),
    "H065": (4, -5),
    "H066": (1, -6),
    "H067": (2, -6),
    "H068": (3, -6),
    "H069": (4, -6),
    "H070": (5, -6),
    "H071": (5, -4),
    "H072": (5, -3),
    "H073": (5, -2),
    "H074": (5, -1),
    "H075": (6, -5),
    "H076": (6, -4),
    "H077": (6, -3),
    "H078": (6, -2),
    "H079": (6, -1),
    "H080": (4, 1),
    "H081": (3, 2),
    "H082": (2, 3),
    "H083": (1, 4),
    "H084": (5, 1),
    "H085": (4, 2),
    "H086": (3, 3),
    "H087": (2, 4),
    "H088": (1, 5),
    "H089": (-1, 5),
    "H090": (-2, 5),
    "H091": (-3, 5),
    "H092": (-4, 5),
    "H093": (-1, 6),
    "H094": (-2, 6),
    "H095": (-3, 6),
    "H096": (-4, 6),
    "H097": (-5, 6),
    "H098": (-1, -5),
    "H099": (-2, -4),
    "H100": (-4, -2),
    "H101": (-3, -3),
    "H102": (-5, -1),
    "H103": (-2, -3),
    "H104": (-1, -4),
    "H105": (-3, -2),
    "H106": (-4, -1),
    "H107": (-5, 4),
    "H108": (-5, 3),
    "H109": (-5, 2),
    "H110": (-5, 1),
    "H111": (-6, 5),
    "H112": (-6, 4),
    "H113": (-6, 3),
    "H114": (-6, 2),
    "H115": (-6, 1),
}

KEEP_STARTING_SPACES_V12 = {
    "green": {(-1, -5), (-2, -4), (-4, -2), (-3, -3), (-5, -1)},
    "white": {(1, -6), (2, -6), (3, -6), (4, -6), (5, -6)},
    "red": {(6, -5), (6, -4), (6, -3), (6, -2), (6, -1)},
    "blue": {(5, 1), (4, 2), (3, 3), (2, 4), (1, 5)},
    "orange": {(-1, 6), (-2, 6), (-3, 6), (-4, 6), (-5, 6)},
    "yellow": {(-6, 5), (-6, 4), (-6, 3), (-6, 2), (-6, 1)},
}

KEEP_SCORING_COLORS_V12 = {
    (2, -4): "blue",
    (-4, 2): "blue",
    (2, 2): "blue",
    (2, -1): "blue",
    (-1, -1): "blue",
    (-2, 1): "blue",
    (4, -2): "blue",
    (-2, 4): "blue",
    (-2, -2): "blue",
    (1, 1): "blue",
    (-1, 2): "blue",
    (1, -2): "blue",
    (3, -2): "green",
    (-2, 3): "green",
    (-1, 3): "green",
    (-2, -1): "green",
    (-1, -2): "green",
    (3, -1): "green",
    (2, -3): "green",
    (1, -3): "green",
    (1, 2): "green",
    (-3, 1): "green",
    (-3, 2): "green",
    (2, 1): "green",
    (-1, 0): "red",
    (-1, 1): "red",
    (0, 1): "red",
    (1, 0): "red",
    (1, -1): "red",
    (0, -1): "red",
    (0, 0): "red",
}

KEEP_BARRELS_V12 = {
(-1, 3), (1, 1), (0, 0), (2, -3), (2, -1), (-2, 1), (1, -3), (-2, 3), (-1, -1)}

KEEP_WALLS_V12 = [
    KeepWall(edges=[edge_key((1, -3), (2, -4)), edge_key((2, -4), (2, -3)), edge_key((2, -3), (3, -4))]),
    KeepWall(edges=[edge_key((-4, 2), (-3, 2)), edge_key((-3, 2), (-4, 3)), edge_key((-4, 3), (-3, 3))]),
    KeepWall(edges=[edge_key((0, 4), (-1, 4)), edge_key((-1, 4), (-1, 5)), edge_key((-1, 5), (-2, 5))]),
    KeepWall(edges=[edge_key((-2, -2), (-1, -2)), edge_key((-1, -2), (-1, -3)), edge_key((-1, -3), (0, -3))]),
    KeepWall(edges=[edge_key((4, -2), (3, -2)), edge_key((3, -2), (4, -3)), edge_key((4, -3), (3, -3))]),
    KeepWall(edges=[edge_key((2, 2), (1, 2)), edge_key((1, 2), (1, 3)), edge_key((1, 3), (0, 3))]),
    KeepWall(edges=[edge_key((1, 0), (0, 0)), edge_key((0, 0), (0, 1)), edge_key((0, 1), (-1, 1))]),
    KeepWall(edges=[edge_key((-1, 3), (-2, 4)), edge_key((-2, 3), (-2, 4)), edge_key((-2, 3), (-3, 4))]),
    KeepWall(edges=[edge_key((3, -5), (4, -5)), edge_key((4, -5), (3, -4)), edge_key((3, -4), (4, -4))]),
    KeepWall(edges=[edge_key((2, -5), (1, -5)), edge_key((1, -5), (1, -4)), edge_key((1, -4), (0, -4))]),
    KeepWall(edges=[edge_key((-3, 5), (-4, 5)), edge_key((-4, 5), (-3, 4)), edge_key((-3, 4), (-4, 4))]),
    KeepWall(edges=[edge_key((1, -1), (0, -1)), edge_key((0, -1), (0, 0)), edge_key((0, 0), (-1, 0))]),
]
def make_keep_layout_v12():
    """Return the user-verified Keep board layout, including corrected wall edges."""
    geometry = build_keep_geometry()
    layout = BoardLayout(
        name="Keep",
        source_reference="keep_full_board_reference.png; user-verified setup transcription v1.4",
        cells=set(geometry["cells"]),
        walls={
            edge_key(a,b)
            for wall in KEEP_WALLS_V12
            for a,b in wall.edges
        },
        barrels=set(KEEP_BARRELS_V12),
        starting_spaces={k:set(v) for k,v in KEEP_STARTING_SPACES_V12.items()},
        scoring_colors=dict(KEEP_SCORING_COLORS_V12),
    )
    return layout

def validate_keep_setup_v12():
    layout = make_keep_layout_v12()
    errors = validate_keep_inventory(layout, KEEP_WALLS_V12)
    if errors:
        raise ValueError("Keep setup v1.2 validation failed: " + "; ".join(errors))
    return {
        "spaces": len(layout.cells),
        "starting_spaces": sum(len(v) for v in layout.starting_spaces.values()),
        "blue_scoring": sum(1 for c in layout.scoring_colors.values() if c=="blue"),
        "green_scoring": sum(1 for c in layout.scoring_colors.values() if c=="green"),
        "red_scoring": sum(1 for c in layout.scoring_colors.values() if c=="red"),
        "barrels": len(layout.barrels),
        "walls": len(KEEP_WALLS_V12),
        "wall_edges": sum(len(w.edges) for w in KEEP_WALLS_V12),
        "all_spaces_ordinary": True,
    }

if __name__ == "__main__":
    print("Keep setup v1.4 validated:", validate_keep_setup_v12())


# ---------------------------------------------------------------------------
# Authoritative JSON board integration and cross-validation (v1.4)
# ---------------------------------------------------------------------------

def load_keep_layout_json(path: str) -> BoardLayout:
    """Load the user-confirmed Keep transcription from its numbered JSON file.

    The JSON uses labels H001-H115; the simulator uses axial coordinates.
    Each wall is represented by its exact three shared edges.
    """
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)

    id_to_hex = {
        cell["id"]: (int(cell["q"]), int(cell["r"]))
        for cell in data["cells"]
    }
    walls = {
        edge_key(id_to_hex[a], id_to_hex[b])
        for wall in data["walls"]
        for a, b in wall["edge_ids"]
    }
    layout = BoardLayout(
        name=data.get("board", "Keep"),
        source_reference=data.get("source_reference", ""),
        cells=set(id_to_hex.values()),
        walls=walls,
        barrels={id_to_hex[cell_id] for cell_id in data["barrels"]},
        starting_spaces={
            color: {id_to_hex[cell_id] for cell_id in ids}
            for color, ids in data["starting_spaces"].items()
        },
        scoring_colors={
            id_to_hex[cell_id]: color
            for color, ids in data["scoring_spaces"].items()
            for cell_id in ids
        },
        perimeter_walls=[
            (id_to_hex[item["cell"]], int(item["edge_index"]))
            for item in data.get("perimeter_walls", [])
        ],
        round_scoring={
            int(rnd): {color: int(points) for color, points in awards.items() if int(points) > 0}
            for rnd, awards in data.get("round_scoring", {}).items()
        },
        round_scoring_display={
            int(rnd): {color: int(points) for color, points in awards.items()}
            for rnd, awards in data.get("round_scoring", {}).items()
        },
        special_rounds=set(int(rnd) for rnd in data.get("special_rounds", [])),
        recommended_players=data.get("recommended_players"),
        symmetry=data.get("symmetry", ""),
    )
    errors = layout.validate()
    if errors:
        raise ValueError("Invalid board JSON: " + "; ".join(errors))
    return layout


def validate_keep_json_integration(path: str) -> dict:
    """Check the JSON board and simulator-native board are identical."""
    json_layout = load_keep_layout_json(path)
    native_layout = make_keep_layout_v12()

    comparisons = {
        "cells_match": json_layout.cells == native_layout.cells,
        "walls_match": json_layout.walls == native_layout.walls,
        "barrels_match": json_layout.barrels == native_layout.barrels,
        "starting_spaces_match":
            json_layout.starting_spaces == native_layout.starting_spaces,
        "scoring_spaces_match":
            json_layout.scoring_colors == native_layout.scoring_colors,
    }
    if not all(comparisons.values()):
        failed = [name for name, passed in comparisons.items() if not passed]
        raise AssertionError("Keep JSON/native mismatch: " + ", ".join(failed))

    return {
        **comparisons,
        "spaces": len(json_layout.cells),
        "starting_spaces": sum(map(len, json_layout.starting_spaces.values())),
        "blue_scoring": sum(1 for c in json_layout.scoring_colors.values() if c == "blue"),
        "green_scoring": sum(1 for c in json_layout.scoring_colors.values() if c == "green"),
        "red_scoring": sum(1 for c in json_layout.scoring_colors.values() if c == "red"),
        "barrels": len(json_layout.barrels),
        "wall_edges": len(json_layout.walls),
    }


def validate_barrel_cover_hex_ray() -> dict:
    """Regression test for a barrel occupying the intervening grenade hex."""
    board = HexBoard(
        cells={(-1, 0), (-2, 1), (-2, 2), (-3, 3)},
        barrels={(-2, 2)},
    )
    line = hex_line((-1, 0), (-3, 3))
    assert line == [(-1, 0), (-2, 1), (-2, 2), (-3, 3)]
    assert board.cover_between((-1, 0), (-3, 3)) == (-2, 2)
    assert board.behind_cover(line)

    # Reproduce the reported seven-die grenade roll: six BLOCKED faces and
    # one BLANK. A single BLOCKED face against a covered target makes it miss;
    # BLANK faces do not override that result.
    class FixedRng:
        def __init__(self, faces):
            self.faces = iter(faces)
        def choice(self, _):
            return next(self.faces)

    recorded_faces = ["BLOCKED"] * 6 + ["BLANK"]
    covered_result = resolve_shot(
        7, behind_cover=True, rng=FixedRng(recorded_faces)
    )
    assert covered_result.faces == tuple(recorded_faces)
    assert not covered_result.hit
    assert "BLOCKED" in covered_result.reason

    # The same roll without cover should hit, proving that BLOCKED only
    # cancels an attack when cover is present.
    open_result = resolve_shot(
        7, behind_cover=False, rng=FixedRng(recorded_faces)
    )
    assert open_result.hit

    return {
        "grenade_hex_ray": line,
        "cover_barrel": (-2, 2),
        "recorded_roll": recorded_faces,
        "covered_attack_missed": not covered_result.hit,
        "passed": True,
    }


if __name__ == "__main__":
    import os
    default_keep_json = os.path.join(os.path.dirname(__file__), "keep_board_setup_v14.json")
    if os.path.exists(default_keep_json):
        print("Keep JSON integration v1.4:", validate_keep_json_integration(default_keep_json))
    print("Barrel cover regression:", validate_barrel_cover_hex_ray())
