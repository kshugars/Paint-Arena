#!/usr/bin/env python3
"""Run three custom 5-player Paint Arena tests with corrected Hard AI."""
from __future__ import annotations
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = ROOT / "scripts" / "run_fairness_simulations.py"
spec = importlib.util.spec_from_file_location("fairness_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

app = runner.app_module()
sim = app.h.SIM
original_worker = app.game_worker
original_loader = sim.load_keep_layout_json
original_player = sim.Player
original_start_positions = sim.initial_starting_positions
active = {"board": None}

# Tree's six-space Blue deployment, ordered left-to-right on the board:
# Blue's three rightmost spaces followed by Orange's three leftmost spaces.
TREE_BLUE_SIX = [
    (3, 3),    # H086
    (2, 4),    # H087
    (1, 5),    # H088
    (-1, 6),   # H093
    (-2, 6),   # H094
    (-3, 6),   # H095
]

def patched_loader(path):
    layout = original_loader(path)
    if active["board"] == "tree":
        layout.starting_spaces["blue"] = set(TREE_BLUE_SIX)
    return layout

def patched_start_positions(board, color, unit_count):
    if active["board"] == "tree" and color == "blue":
        if unit_count != 3:
            raise ValueError(f"Expected three Blue units in Tree test, got {unit_count}")
        # Confirmed deployment: spaces 1, 3, and 6 of the six-space row.
        return [TREE_BLUE_SIX[i] for i in (0, 2, 5)]
    return original_start_positions(board, color, unit_count)

def patched_player(name, color, *args, **kwargs):
    energy = None
    if active["board"] == "bloom":
        energy = {"orange": 0, "white": 2}.get(color.lower())
    elif active["board"] == "whirl":
        energy = {"blue": 0, "yellow": 0}.get(color.lower())
    if energy is not None:
        kwargs["energy"] = energy
    return original_player(name, color, *args, **kwargs)

def custom_worker(config, seed, generation, bridge=None):
    active["board"] = str(config.get("board", "")).lower()
    sim.load_keep_layout_json = patched_loader
    sim.initial_starting_positions = patched_start_positions
    sim.Player = patched_player
    try:
        return original_worker(config, seed, generation, bridge)
    finally:
        sim.load_keep_layout_json = original_loader
        sim.initial_starting_positions = original_start_positions
        sim.Player = original_player
        active["board"] = None

app.game_worker = custom_worker
app.save_configured_log = lambda *args, **kwargs: None

CONFIGS = [
    {
        "config_id": "BLOOM-5P-01-ENERGY",
        "board": "bloom",
        "player_count": 5,
        "positions": ["green", "white", "red", "blue", "orange"],
        "seed_start": 202612280001,
    },
    {
        "config_id": "WHIRL-5P-02-ENERGY",
        "board": "whirl",
        "player_count": 5,
        "positions": ["green", "white", "red", "blue", "yellow"],
        "seed_start": 202612280201,
    },
    {
        "config_id": "TREE-5P-02-BLUE-SIX-STARTS",
        "board": "tree",
        "player_count": 5,
        "positions": ["green", "white", "red", "blue", "yellow"],
        "seed_start": 202612280401,
    },
]

runner.OUT = ROOT / "results" / "custom_five_player_energy_test"
runner.OUT.mkdir(parents=True, exist_ok=True)

for row in CONFIGS:
    print(f"Starting {row['config_id']}: 120 games", flush=True)
    runner.run_one(
        app, row, per_seat=10, resume=False,
        start_index=0, game_count=None, seed_offset=0,
        games_per_config=120,
    )

runner.merge_parts()
runner.summarize()

# Validate every expected record and status before the workflow can save results.
for row in CONFIGS:
    path = runner.OUT / f"config_{row['config_id']}.jsonl"
    if not path.exists():
        raise SystemExit(f"Missing output for {row['config_id']}")
    records = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(records) != 120:
        raise SystemExit(f"{row['config_id']}: expected 120 records, found {len(records)}")
    import json
    failed = [json.loads(line) for line in records if json.loads(line).get("status") != "complete"]
    if failed:
        raise SystemExit(f"{row['config_id']}: {len(failed)} games did not complete")
print("SUCCESS: all 360 custom games completed.", flush=True)
