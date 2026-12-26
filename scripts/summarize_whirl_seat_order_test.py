#!/usr/bin/env python3
"""Summarize fully crossed Whirl 3-player diagnostic results."""
from __future__ import annotations
import csv, json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTS = ROOT / "results" / "whirl_factorial_parts"
OUT = ROOT / "results" / "whirl_factorial_test"

def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

def add_stat(d, key, won, points):
    v = d[key]
    v[0] += 1
    v[1] += int(won)
    v[2] += points

def rows_for(d):
    return [[*k, v[0], v[1], round(100*v[1]/v[0], 2), round(v[2]/v[0], 2)]
            for k, v in sorted(d.items())]

def main():
    games = []
    for path in sorted(PARTS.glob("part_*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                if item.get("status") == "complete":
                    games.append(item)
    if not games:
        raise SystemExit("No completed Whirl factorial diagnostic games found")
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "games.jsonl").open("w", encoding="utf-8") as f:
        for g in sorted(games, key=lambda x: (x["config_id"], x["seed"], x["permutation_index"])):
            f.write(json.dumps(g, separators=(",", ":"), sort_keys=True) + "\n")

    seat, color, first, profile = (defaultdict(lambda: [0,0,0]) for _ in range(4))
    position_first, position_profile, first_profile = (defaultdict(lambda: [0,0,0]) for _ in range(3))
    seed_permutations = defaultdict(set)
    for g in games:
        cfg, first_color = g["config_id"], g["first_player_color"]
        seed_permutations[(cfg, g["seed"])].add(g["permutation_index"])
        for idx, c in enumerate(g["player_list_order"]):
            p = next(x for x in g["standings"] if x["color"] == c)
            won = g["winner_color"] == c
            points, personality = p["points"], p["ai_profile"]
            add_stat(seat, (cfg, idx), won, points)
            add_stat(color, (cfg, c), won, points)
            add_stat(profile, (cfg, personality), won, points)
            add_stat(position_first, (cfg, c, first_color), won, points)
            add_stat(position_profile, (cfg, c, personality), won, points)
            add_stat(first_profile, (cfg, first_color, personality), won, points)
        first[(cfg, first_color)][0] += 1
        first[(cfg, first_color)][1] += int(g["winner_color"] == first_color)

    write_csv(OUT / "by_player_list_seat.csv",
              ["config_id","player_list_index","games","wins","win_rate_pct","average_points"], rows_for(seat))
    write_csv(OUT / "by_starting_position.csv",
              ["config_id","starting_position","games","wins","win_rate_pct","average_points"], rows_for(color))
    write_csv(OUT / "by_personality.csv",
              ["config_id","personality","games","wins","win_rate_pct","average_points"], rows_for(profile))
    write_csv(OUT / "by_position_and_first_player.csv",
              ["config_id","starting_position","first_player_color","games","wins","win_rate_pct","average_points"], rows_for(position_first))
    write_csv(OUT / "by_position_and_personality.csv",
              ["config_id","starting_position","personality","games","wins","win_rate_pct","average_points"], rows_for(position_profile))
    write_csv(OUT / "by_first_player_and_personality.csv",
              ["config_id","first_player_color","personality","games","wins","win_rate_pct","average_points"], rows_for(first_profile))
    write_csv(OUT / "by_first_player.csv",
              ["config_id","first_player_color","games_as_first","wins_as_first","win_rate_when_first_pct"],
              [[*k,v[0],v[1],round(100*v[1]/v[0],2)] for k,v in sorted(first.items())])

    paired = sum(len(v) == 6 for v in seed_permutations.values())
    print(f"Completed games: {len(games)}")
    print(f"Complete six-permutation seed blocks: {paired} of {len(seed_permutations)}")
    print(f"Summary files: {OUT}")

if __name__ == "__main__":
    main()
