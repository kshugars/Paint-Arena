#!/usr/bin/env python3
"""Combine and summarize the controlled Whirl 3-player seat-order test."""
from __future__ import annotations
import csv, json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTS = ROOT / "results" / "whirl_seat_order_parts"
OUT = ROOT / "results" / "whirl_seat_order_test"

def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

def main():
    games = []
    for path in sorted(PARTS.glob("part_*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                if item.get("status") == "complete":
                    games.append(item)
    if not games:
        raise SystemExit("No completed Whirl seat-order test games were downloaded")
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "games.jsonl").open("w", encoding="utf-8") as f:
        for g in sorted(games, key=lambda x: (x["config_id"], x["seed"], x["permutation_index"])):
            f.write(json.dumps(g, separators=(",", ":"), sort_keys=True) + "\n")

    seat = defaultdict(lambda: [0, 0, 0])  # games, wins, points
    color = defaultdict(lambda: [0, 0, 0])
    first = defaultdict(lambda: [0, 0])
    profile = defaultdict(lambda: [0, 0, 0])
    for g in games:
        first[(g["config_id"], g["first_player_color"])][0] += 1
        if g["winner_color"] == g["first_player_color"]:
            first[(g["config_id"], g["first_player_color"])][1] += 1
        for idx, c in enumerate(g["player_list_order"]):
            p = next(x for x in g["standings"] if x["color"] == c)
            s = seat[(g["config_id"], idx)]
            s[0] += 1
            s[2] += p["points"]
            if g["winner_color"] == c:
                s[1] += 1
            z = color[(g["config_id"], c)]
            z[0] += 1
            z[2] += p["points"]
            if g["winner_color"] == c:
                z[1] += 1
            q = profile[(g["config_id"], p["ai_profile"])]
            q[0] += 1
            q[2] += p["points"]
            if g["winner_color"] == c:
                q[1] += 1

    def rows_for(d):
        return [[*k, v[0], v[1], round(100*v[1]/v[0], 2), round(v[2]/v[0], 2)] for k, v in sorted(d.items())]
    write_csv(OUT / "by_player_list_seat.csv",
              ["config_id", "player_list_index", "games", "wins", "win_rate_pct", "average_points"],
              rows_for(seat))
    write_csv(OUT / "by_starting_position.csv",
              ["config_id", "starting_position", "games", "wins", "win_rate_pct", "average_points"],
              rows_for(color))
    write_csv(OUT / "by_personality.csv",
              ["config_id", "personality", "games", "wins", "win_rate_pct", "average_points"],
              rows_for(profile))
    write_csv(OUT / "by_first_player.csv",
              ["config_id", "first_player_color", "games_as_first", "wins_as_first", "win_rate_when_first_pct"],
              [[*k, v[0], v[1], round(100*v[1]/v[0], 2)] for k, v in sorted(first.items())])

    counts = defaultdict(set)
    for g in games:
        counts[(g["config_id"], g["seed"])].add(g["permutation_index"])
    paired = sum(len(v) == 6 for v in counts.values())
    print(f"Completed games: {len(games)}")
    print(f"Complete six-permutation seed blocks: {paired} of {len(counts)} per-configuration seed blocks")
    print(f"Summary files: {OUT}")

if __name__ == "__main__":
    main()
