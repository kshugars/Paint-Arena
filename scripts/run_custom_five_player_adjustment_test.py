#!/usr/bin/env python3
"""Run or summarize the custom five-player Paint Arena tests."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = ROOT / "scripts" / "run_fairness_simulations.py"
spec = importlib.util.spec_from_file_location("fairness_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

CONFIGS = [
    {
        "config_id": "BLOOM-5P-01-ORANGE0-RED7",
        "board": "bloom",
        "player_count": 5,
        "positions": ["green", "white", "red", "blue", "orange"],
        "seed_start": 202612300001,
    },
    {
        "config_id": "WHIRL-5P-02-RED10-WHITE7",
        "board": "whirl",
        "player_count": 5,
        "positions": ["green", "white", "red", "blue", "yellow"],
        "seed_start": 202612300201,
    },
    {
        "config_id": "TREE-5P-02-BLUE6-GREEN7-WHITE10",
        "board": "tree",
        "player_count": 5,
        "positions": ["green", "white", "red", "blue", "yellow"],
        "seed_start": 202612300401,
    },
]

# Tree Blue's six available spaces, ordered left-to-right. The three units
# occupy spaces 1, 3, and 6, as confirmed by the user.
TREE_BLUE_SIX = [
    (3, 3),    # H086
    (2, 4),    # H087
    (1, 5),    # H088
    (-1, 6),   # H093
    (-2, 6),   # H094
    (-3, 6),   # H095
]


def configure_custom_rules(app):
    sim = app.h.SIM
    original_worker = app.game_worker
    original_loader = sim.load_keep_layout_json
    original_player = sim.Player
    original_start_positions = sim.initial_starting_positions
    active = {"board": None}

    def patched_loader(path):
        layout = original_loader(path)
        if active["board"] == "tree":
            layout.starting_spaces["blue"] = set(TREE_BLUE_SIX)
        return layout

    def patched_start_positions(board, color, unit_count):
        if active["board"] == "tree" and color == "blue":
            if unit_count != 3:
                raise ValueError(
                    f"Expected three Blue units in Tree test, got {unit_count}"
                )
            return [TREE_BLUE_SIX[i] for i in (0, 2, 5)]
        return original_start_positions(board, color, unit_count)

    def patched_player(name, color, *args, **kwargs):
        color_key = color.lower()
        energy = None
        points = None
        if active["board"] == "bloom":
            energy = {"orange": 0, "red": 7}.get(color_key)
        elif active["board"] == "tree":
            energy = {"blue": 6, "green": 7, "white": 10}.get(color_key)
        if active["board"] == "whirl":
            energy = 5
            points = {"red": 10, "white": 7, "green": 5}.get(color_key)
        if energy is not None:
            kwargs["energy"] = energy
        if points is not None:
            kwargs["points"] = points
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


def validate_config_output(config, output_dir):
    path = output_dir / f"config_{config['config_id']}.jsonl"
    if not path.exists():
        raise SystemExit(f"Missing output for {config['config_id']}")
    records = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(records) != 120:
        raise SystemExit(
            f"{config['config_id']}: expected 120 records, found {len(records)}"
        )
    incomplete = [r for r in records if r.get("status") != "complete"]
    if incomplete:
        raise SystemExit(
            f"{config['config_id']}: {len(incomplete)} games are not complete"
        )
    print(f"VALIDATED {config['config_id']}: 120/120 complete", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config-id")
    parser.add_argument("--output-dir", default="results/custom_five_player_final_adjustment_test")
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    runner.OUT = output_dir if output_dir.is_absolute() else ROOT / output_dir
    runner.OUT.mkdir(parents=True, exist_ok=True)

    if args.summarize_only:
        runner.merge_parts()
        for config in CONFIGS:
            validate_config_output(config, runner.OUT)
        runner.summarize()
        print("SUCCESS: all three adjustment configurations have 360 complete games.")
        return

    if not args.config_id:
        parser.error("--config-id is required unless --summarize-only is used")
    selected = [c for c in CONFIGS if c["config_id"] == args.config_id]
    if not selected:
        parser.error(f"Unknown configuration ID: {args.config_id}")

    app = runner.app_module()
    configure_custom_rules(app)
    runner.validate(selected, app, games_per_config=120)

    # This is a fresh experiment with its own output directory; no prior
    # experiment artifacts or partial games are reused.
    runner.merge_parts()

    config = selected[0]
    print(f"Running {config['config_id']} (120 games expected)", flush=True)
    runner.run_one(
        app,
        config,
        per_seat=10,
        resume=True,
        start_index=0,
        game_count=120,
        seed_offset=0,
        games_per_config=120,
    )
    runner.merge_parts()
    validate_config_output(config, runner.OUT)
    runner.summarize()


if __name__ == "__main__":
    main()
