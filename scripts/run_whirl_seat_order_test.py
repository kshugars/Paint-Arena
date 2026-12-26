#!/usr/bin/env python3
"""Fully crossed Whirl 3-player diagnostic for seat, initiative, and AI profile effects."""
from __future__ import annotations
import argparse, csv, itertools, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEDULE = ROOT / "paint_arena_fairness_simulation_schedule_revised.csv"
OUT = ROOT / "results" / "whirl_factorial_parts"
PROFILES = ("hard_normal", "hard_rusher", "hard_turtle", "hard_banker", "hard_zone_holder", "hard_demolitionist")
PROFILE_ASSIGNMENTS = tuple(itertools.permutations(PROFILES, 3))
CONFIG_IDS = ("WHIRL-3P-01", "WHIRL-3P-02")
SEED_BASE = 202700000000
GAMES_REQUIRED = len(PROFILE_ASSIGNMENTS) * 3  # every ordered profile triple crossed with every first player

def load_rows():
    with SCHEDULE.open(encoding="utf-8-sig", newline="") as f:
        return {r["config_id"]: r for r in csv.DictReader(f)}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config-id", required=True, choices=CONFIG_IDS)
    p.add_argument("--permutation-index", type=int, required=True, choices=range(6))
    p.add_argument("--games", type=int, default=GAMES_REQUIRED)
    a = p.parse_args()
    if a.games != GAMES_REQUIRED:
        p.error(f"Use exactly {GAMES_REQUIRED} seed blocks for the fully crossed design")
    row = load_rows()[a.config_id]
    colors = json.loads(row["starting_positions_json"])
    permutations = list(itertools.permutations(colors))
    player_order = list(permutations[a.permutation_index])

    sys.path.insert(0, str(ROOT))
    import paint_arena_web_ui_v1 as app
    missing = [x for x in PROFILES if x not in app.HARD_PERSONALITY_LABELS]
    if missing:
        raise RuntimeError("Missing Hard profiles: " + ", ".join(missing))
    app.save_configured_log = lambda *args, **kwargs: None

    # Keep physical bidding/initiative order fixed across all six list permutations.
    import paint_arena_engine_v19 as engine
    game_class = engine.PaintArenaGame
    if not getattr(game_class, "_whirl_stable_order_patch", False):
        original_init = game_class.__init__
        original_cleanup = game_class.score_and_cleanup

        def init_with_stable_order(self, *args, **kwargs):
            original_init(self, *args, **kwargs)
            self._whirl_priority_colors = tuple(colors)
            self._whirl_first_color = self.players[self.first_player_index].color

        def stable_bidding_order(self):
            by_color = {player.color: player for player in self.players}
            start = self._whirl_priority_colors.index(self._whirl_first_color)
            cycle = self._whirl_priority_colors
            return [by_color[color] for color in cycle[start:] + cycle[:start]]

        def cleanup_with_stable_order(self):
            original_cleanup(self)
            next_index = (self._whirl_priority_colors.index(self._whirl_first_color) + 1) % len(self._whirl_priority_colors)
            self._whirl_first_color = self._whirl_priority_colors[next_index]
            self.first_player_index = next(i for i, player in enumerate(self.players)
                                           if player.color == self._whirl_first_color)

        game_class.__init__ = init_with_stable_order
        game_class.bidding_order = stable_bidding_order
        game_class.score_and_cleanup = cleanup_with_stable_order
        game_class._whirl_stable_order_patch = True

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"part_{a.config_id}_{a.permutation_index}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for i in range(a.games):
            seed = SEED_BASE + i
            # Cross all 120 ordered assignments of three distinct profiles from
            # six, with each of the three starting colors first exactly once.
            assignment = PROFILE_ASSIGNMENTS[i // 3]
            profile_by_color = dict(zip(colors, assignment))
            first_color = colors[i % 3]
            first_index = player_order.index(first_color)
            config = {
                "board": "whirl",
                "players": [
                    {"color": c, "control": "ai", "difficulty": "hard",
                     "profile": profile_by_color[c]}
                    for c in player_order
                ],
                "first_player_index": first_index,
                "faster_movement": False,
            }
            bridge = app.Bridge()
            bridge.batch_mode = True
            bridge.generation = 1
            bridge.started = True
            bridge.worker_active = True
            bridge.finished = False
            bridge.seed = seed
            bridge.config = config
            bridge.auto_execute = True
            bridge.stage = "WHIRL_FACTORIAL_TEST"
            started = time.perf_counter()
            app.game_worker(config, seed, 1, bridge)
            elapsed = round(time.perf_counter() - started, 4)
            game = bridge.game
            if bridge.error:
                raise RuntimeError(f"{a.config_id} seed {seed}: {bridge.error}")
            if game is None or not game.game_over:
                raise RuntimeError(f"{a.config_id} seed {seed}: game did not complete (stage={bridge.stage})")
            standings = [
                {"rank": rank, "color": player.color, "points": player.points,
                 "ai_profile": profile_by_color[player.color]}
                for rank, player in enumerate(game.standings(), 1)
            ]
            result = {
                "config_id": a.config_id, "board": "whirl", "seed": seed,
                "permutation_index": a.permutation_index,
                "player_list_order": player_order, "first_player_index": first_index,
                "first_player_color": first_color, "profile_by_color": profile_by_color,
                "winner_color": game.winner().color if game.winner() else "TIE",
                "rounds_completed": game.round_index, "duration_seconds": elapsed,
                "standings": standings, "status": "complete",
            }
            f.write(json.dumps(result, separators=(",", ":"), sort_keys=True) + "\n")
            f.flush()
            print(f"{a.config_id} permutation {a.permutation_index} game {i+1}/{a.games}: winner={result['winner_color']} first={first_color}", flush=True)
    print(f"Saved {path}")

if __name__ == "__main__":
    main()
