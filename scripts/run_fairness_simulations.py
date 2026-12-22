#!/usr/bin/env python3
from __future__ import annotations
import argparse,csv,json,os,sys,time
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCHEDULE=ROOT/"paint_arena_fairness_simulation_schedule_revised.csv"
OUT=ROOT/"results"
BOARD_FILES={"keep":"keep_board_setup_v14.json","bloom":"bloom_board_setup_v1.json","whirl":"whirl_board_setup_v1.json","tree":"tree_board_setup_v1.json","funnel":"funnel_board_setup_v1.json","spark":"spark_board_setup_v1.json"}
PROFILE="hard_normal"

def schedule():
    with SCHEDULE.open(encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
    if len(rows)!=126: raise RuntimeError(f"Expected 126 configurations, got {len(rows)}")
    for r in rows:
        for k in ("player_count","games_to_run","games_per_player","seed_start","seed_end"): r[k]=int(r[k])
        r["positions"]=json.loads(r["starting_positions_json"])
        if len(r["positions"])!=r["player_count"]: raise RuntimeError("Invalid positions: "+r["config_id"])
    return rows

def app_module():
    sys.path.insert(0,str(ROOT))
    import paint_arena_web_ui_v1 as app
    return app

def validate(rows,app):
    missing=[f for f in BOARD_FILES.values() if not (ROOT/f).is_file()]
    if missing: raise RuntimeError("Missing board setup JSON: "+", ".join(missing))
    if "hard_normal" not in app.HARD_PERSONALITY_LABELS: raise RuntimeError("Hard Tactician is not registered")
    total=sum(r["player_count"]*r["games_per_player"] for r in rows)
    if total!=3960: raise RuntimeError(f"Expected 3960 games, got {total}")
    return total

def play(app,row,seed,index):
    colors=row["positions"]
    config={"board":row["board"],"players":[{"color":c,"control":"ai","difficulty":"hard","profile":PROFILE} for c in colors],
            "first_player_index":index%len(colors),"faster_movement":False}
    bridge=app.Bridge()
    bridge.batch_mode=True; bridge.generation=1; bridge.started=True; bridge.worker_active=True
    bridge.finished=False; bridge.seed=seed; bridge.config=config; bridge.auto_execute=True
    bridge.stage="FAIRNESS_SIMULATION"
    t=time.perf_counter()
    app.game_worker(config,seed,1,bridge)
    elapsed=round(time.perf_counter()-t,4)
    game=bridge.game
    if bridge.error: raise RuntimeError(str(bridge.error)[:2500])
    if game is None or not game.game_over: raise RuntimeError(f"Worker ended early (stage={bridge.stage}, round={getattr(game,'round_index',None)})")
    winner=game.winner()
    standings=[]
    for rank,p in enumerate(game.standings(),1):
        standings.append({"rank":rank,"player":p.name,"color":p.color,"points":p.points,"energy":p.energy,
          "kill_track":p.kill_track,"respawn_track":p.respawn_track,"ability_track":p.ability_track,
          "score_breakdown":{"red":p.score_by_source.get("red_scoring_space",0),"green":p.score_by_source.get("green_scoring_space",0),
          "blue":p.score_by_source.get("blue_scoring_space",0),"energy":p.score_by_source.get("special_energy",0),
          "kill":p.score_by_source.get("special_kill",0),"respawn":p.score_by_source.get("special_respawn",0),
          "ability":p.score_by_source.get("special_ability",0)}})
    return {"config_id":row["config_id"],"board":row["board"],"player_count":row["player_count"],"seed":seed,
      "first_player_index":config["first_player_index"],"starting_positions":colors,"ai_profile":PROFILE,
      "ai_version":str(app.hard_ai_module.AGENT_VERSION),"status":"complete","winner_color":winner.color if winner else "TIE",
      "rounds_completed":game.round_index,"duration_seconds":elapsed,"standings":standings,"event_count":len(game.events),
      "ai_planning_metrics":list(bridge.planning_metrics)}

def run_one(app,row,per_seat,resume):
    OUT.mkdir(parents=True,exist_ok=True); path=OUT/f"config_{row['config_id']}.jsonl"
    records={}
    if resume and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                x=json.loads(line);records[int(x["seed"])]=x
    count=row["player_count"]*per_seat
    for i in range(count):
        seed=row["seed_start"]+i
        if records.get(seed,{}).get("status")=="complete": continue
        try: result=play(app,row,seed,i)
        except Exception as e:
            result={"config_id":row["config_id"],"board":row["board"],"player_count":row["player_count"],
              "seed":seed,"first_player_index":i%row["player_count"],"starting_positions":row["positions"],
              "ai_profile":PROFILE,"status":"failed","error":f"{type(e).__name__}: {e}"[:2500]}
            print(f"{row['config_id']} seed {seed} failed: {result['error']}",flush=True)
        records[seed]=result
        tmp=path.with_suffix(".tmp")
        with tmp.open("w",encoding="utf-8",newline="\n") as f:
            for key in sorted(records): f.write(json.dumps(records[key],separators=(",",":"),sort_keys=True)+"\n")
            f.flush();os.fsync(f.fileno())
        tmp.replace(path)
        print(f"{row['config_id']}: {sum(v.get('status')=='complete' for v in records.values())}/{count} complete",flush=True)
    return path

def summarize():
    totals=defaultdict(lambda:{"games":0,"wins":0,"ties":0,"points":0})
    for path in sorted(OUT.glob("config_*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip(): continue
            g=json.loads(line)
            if g.get("status")!="complete": continue
            for p in g["standings"]:
                x=totals[(g["board"],g["player_count"],p["color"])]
                x["games"]+=1;x["points"]+=p["points"]
                if g["winner_color"]==p["color"]:x["wins"]+=1
                elif g["winner_color"]=="TIE":x["ties"]+=1
    import csv
    with (OUT/"position_summary.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(["board","player_count","team_color","games","wins","ties","win_rate_pct","average_points"])
        for (b,n,c),x in sorted(totals.items()):
            w.writerow([b,n,c,x["games"],x["wins"],x["ties"],round(100*x["wins"]/x["games"],2),round(x["points"]/x["games"],3)])
    return OUT/"position_summary.csv"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config-id");p.add_argument("--games-per-player",type=int,default=10)
    p.add_argument("--validate-only",action="store_true");p.add_argument("--summarize-only",action="store_true")
    p.add_argument("--no-resume",action="store_true")
    a=p.parse_args()
    if a.summarize_only: print(summarize());return
    if not 1<=a.games_per_player<=10:p.error("--games-per-player must be 1..10")
    rows=schedule();app=app_module();print(f"Validated {len(rows)} configurations / {validate(rows,app)} full-schedule games")
    if a.validate_only:return
    selected=[r for r in rows if not a.config_id or r["config_id"]==a.config_id]
    if not selected:p.error("Unknown configuration ID")
    # Benchmark records are kept in Git, not inserted into production Supabase history.
    app.save_configured_log=lambda *args,**kwargs:None
    for r in selected: print("Saved",run_one(app,r,a.games_per_player,not a.no_resume))
    print("Summary:",summarize())

if __name__=="__main__":main()
