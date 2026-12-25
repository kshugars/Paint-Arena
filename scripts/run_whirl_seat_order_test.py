#!/usr/bin/env python3
"""Controlled Whirl 3-player seat-order test.

Runs one of the two rotationally equivalent 3-player setups with a selected
player-list permutation. Paired runs use identical seeds; profiles stay tied
to colors, while player-list order and first-player color are balanced.
"""
from __future__ import annotations
import argparse, csv, itertools, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEDULE = ROOT / "paint_arena_fairness_simulation_schedule_revised.csv"
OUT = ROOT / "results" / "whirl_seat_order_parts"
PROFILES = ("hard_normal", "hard_rusher", "hard_turtle", "hard_banker", "hard_zone_holder", "hard_demolitionist")
CONFIG_IDS = ("WHIRL-3P-01", "WHIRL-3P-02")
SEED_BASE = 202699000000

def load_rows():
    with SCHEDULE.open(encoding="utf-8-sig", newline="") as f:
        rows = {r["config_id"]: r for r in csv.DictReader(f)}
    return rows

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config-id", required=True, choices=CONFIG_IDS)
    p.add_argument("--permutation-index", type=int, required=True, choices=range(6))
    p.add_argument("--games", type=int, default=21)
    a = p.parse_args()
    if a.games < 1:
        p.error("--games must be positive")
    rows = load_rows()
    row = rows[a.config_id]
    colors = json.loads(row["starting_positions_json"])
    permutations = list(itertools.permutations(colors))
    order = list(permutations[a.permutation_index])

    sys.path.insert(0, str(ROOT))
    import paint_arena_web_ui_v1 as app
    missing = [x for x in PROFILES if x not in app.HARD_PERSONALITY_LABELS]
    if missing:
        raise RuntimeError("Missing Hard profiles: " + ", ".join(missing))
    app.save_configured_log = lambda *args, **kwargs: None

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"part_{a.config_id}_{a.permutation_index}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for i in range(a.games):
            seed = SEED_BASE + i
            # Stable profile assignment per physical color and seed, identical
            # across all six player-list permutations for this configuration.
            profile_by_color = {
                color: PROFILES[(i + sorted(colors).index(color)) % len(PROFILES)]
                for color in colors
            }
            # Keep the same first-player color for all six permutations of a
            # seed. With 21 seed blocks, each color is first in exactly seven
            # blocks, so priority is both paired and exactly balanced.
            first_color = colors[i % 3]
            first_index = order.index(first_color)
            config = {
                "board": "whirl",
                "players": [
                    {"color": c, "control": "ai", "difficulty": "hard",
                     "profile": profile_by_color[c]}
                    for c in order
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
            bridge.stage = "WHIRL_SEAT_ORDER_TEST"
            started = time.perf_counter()
            app.game_worker(config, seed, 1, bridge)
            elapsed = round(time.perf_counter() - started, 4)
            game = bridge.game
            if bridge.error:
                raise RuntimeError(f"{a.config_id} seed {seed}: {bridge.error}")
            if game is None or not game.game_over:
                raise RuntimeError(f"{a.config_id} seed {seed}: game did not complete (stage={bridge.stage})")
            standings = []
            for rank, player in enumerate(game.standings(), 1):
                standings.append({
                    "rank": rank, "color": player.color, "points": player.points,
                    "ai_profile": profile_by_color[player.color],
                })
            result = {
                "config_id": a.config_id, "board": "whirl", "seed": seed,
                "permutation_index": a.permutation_index,
                "player_list_order": order, "first_player_index": first_index,
                "first_player_color": first_color,
                "profile_by_color": profile_by_color,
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
