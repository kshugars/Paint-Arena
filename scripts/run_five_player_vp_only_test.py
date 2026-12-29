#!/usr/bin/env python3
"""Run VP-only handicapped 5-player fairness experiments in independent shards."""
from __future__ import annotations
import argparse, importlib.util, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("fairness_runner", ROOT / "scripts" / "run_fairness_simulations.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

CONFIGS = [
 {"config_id":"BLOOM-5P-01-VP","board":"bloom","player_count":5,"positions":["green","white","red","blue","orange"],"seed_start":202612213001,"bonuses":{"blue":3,"green":2,"orange":0,"red":4,"white":2}},
 {"config_id":"WHIRL-5P-02-VP","board":"whirl","player_count":5,"positions":["green","white","red","blue","yellow"],"seed_start":202612214301,"bonuses":{"blue":0,"green":5,"red":7,"white":8,"yellow":0}},
 {"config_id":"TREE-5P-02-VP","board":"tree","player_count":5,"positions":["green","white","red","blue","yellow"],"seed_start":202612216601,"bonuses":{"blue":1,"green":2,"red":5,"white":2,"yellow":0}},
]

def configure(app, bonuses):
    sim = app.h.SIM
    original = sim.Player
    def patched(name, color, *args, **kwargs):
        kwargs["points"] = int(bonuses.get(color.lower(), 0))
        return original(name, color, *args, **kwargs)
    sim.Player = patched
    return lambda: setattr(sim, "Player", original)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config-id",required=True)
    p.add_argument("--start-index",type=int,required=True)
    p.add_argument("--game-count",type=int,default=100)
    p.add_argument("--output-dir",required=True)
    a=p.parse_args()
    matches=[c for c in CONFIGS if c["config_id"]==a.config_id]
    if len(matches)!=1: p.error("Unknown configuration ID")
    c=matches[0]
    if a.start_index<0 or a.game_count<1 or a.start_index+a.game_count>500: p.error("Shard must fit within 500 games")
    out=Path(a.output_dir)
    runner.OUT=out if out.is_absolute() else ROOT/out
    runner.OUT.mkdir(parents=True,exist_ok=True)
    app=runner.app_module()
    runner.validate([c],app,games_per_config=500)
    restore=configure(app,c["bonuses"])
    try:
        runner.run_one(app,c,per_seat=100,resume=False,start_index=a.start_index,game_count=a.game_count,seed_offset=0,games_per_config=500)
    finally:
        restore()
    runner.merge_parts()
    f=runner.OUT/f"config_{c['config_id']}.jsonl"
    rows=[json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
    if len(rows)!=a.game_count or any(x.get("status")!="complete" for x in rows):
        raise SystemExit(f"Shard validation failed: expected {a.game_count} complete games, got {len(rows)}")
    print(f"VALIDATED {c['config_id']} shard {a.start_index}-{a.start_index+a.game_count-1}: {len(rows)} complete games")

if __name__=="__main__": main()
