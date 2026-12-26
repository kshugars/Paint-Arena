#!/usr/bin/env python3
from __future__ import annotations
import argparse,csv,json,os,sys,time
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCHEDULE=ROOT/"paint_arena_fairness_simulation_schedule_revised.csv"
OUT=ROOT/"results"
BOARD_FILES={"keep":"keep_board_setup_v14.json","bloom":"bloom_board_setup_v1.json","whirl":"whirl_board_setup_v1.json","tree":"tree_board_setup_v1.json","funnel":"funnel_board_setup_v1.json","spark":"spark_board_setup_v1.json"}
PROFILES=("hard_normal","hard_rusher","hard_turtle","hard_banker","hard_zone_holder","hard_demolitionist")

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

def validate(rows,app,games_per_config=None):
    missing=[f for f in BOARD_FILES.values() if not (ROOT/f).is_file()]
    if missing: raise RuntimeError("Missing board setup JSON: "+", ".join(missing))
    missing_profiles=[p for p in PROFILES if p not in app.HARD_PERSONALITY_LABELS]
    if missing_profiles: raise RuntimeError("Missing registered Hard personalities: "+", ".join(missing_profiles))
    total=sum(games_per_config if games_per_config is not None else r["player_count"]*r["games_per_player"] for r in rows)
    if games_per_config is None and total!=3960: raise RuntimeError(f"Expected 3960 baseline games, got {total}")
    return total

def play(app,row,seed,index):
    colors=row["positions"]
    rotation=(index//len(colors))%len(PROFILES)
    assigned=[PROFILES[(rotation+seat)%len(PROFILES)] for seat in range(len(colors))]
    profile_by_color=dict(zip(colors,assigned))
    config={"board":row["board"],"players":[{"color":c,"control":"ai","difficulty":"hard","profile":profile_by_color[c]} for c in colors],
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
          "kill_track":p.kill_track,"respawn_track":p.respawn_track,"ability_track":p.ability_track,"ai_profile":profile_by_color[p.color],
          "score_breakdown":{"red":p.score_by_source.get("red_scoring_space",0),"green":p.score_by_source.get("green_scoring_space",0),
          "blue":p.score_by_source.get("blue_scoring_space",0),"energy":p.score_by_source.get("special_energy",0),
          "kill":p.score_by_source.get("special_kill",0),"respawn":p.score_by_source.get("special_respawn",0),
          "ability":p.score_by_source.get("special_ability",0)}})
    return {"config_id":row["config_id"],"board":row["board"],"player_count":row["player_count"],"seed":seed,
      "first_player_index":config["first_player_index"],"starting_positions":colors,"ai_profile":"mixed_hard_personalities","profile_by_color":profile_by_color,
      "ai_version":str(app.hard_ai_module.AGENT_VERSION),"status":"complete","winner_color":winner.color if winner else "TIE",
      "rounds_completed":game.round_index,"duration_seconds":elapsed,"standings":standings,"event_count":len(game.events),
      "ai_planning_metrics":list(bridge.planning_metrics)}

def read_records(path):
    records={}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item=json.loads(line);records[int(item["seed"])]=item
    return records

def write_records(path,records):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    with tmp.open("w",encoding="utf-8",newline="") as f:
        for seed in sorted(records):
            f.write(json.dumps(records[seed],separators=(",",":"),sort_keys=True)+"\n")
        f.flush();os.fsync(f.fileno())
    tmp.replace(path)

def run_one(app,row,per_seat,resume,start_index=0,game_count=None,seed_offset=0,games_per_config=None):
    OUT.mkdir(parents=True,exist_ok=True)
    consolidated=OUT/f"config_{row['config_id']}.jsonl"
    records=read_records(consolidated) if resume else {}
    total=games_per_config if games_per_config is not None else row["player_count"]*per_seat
    end=total if game_count is None else min(total,start_index+game_count)
    if start_index<0 or start_index>=total or end<=start_index:
        raise ValueError(f"Invalid shard range {start_index}:{end} for {row['config_id']} ({total} games)")
    part=OUT/"parts"/f"part_{row['config_id']}_{start_index}.jsonl"
    if part.exists(): part.unlink()
    for i in range(start_index,end):
        seed=row["seed_start"]+seed_offset+i
        if records.get(seed,{}).get("status")=="complete": continue
        try: result=play(app,row,seed,i)
        except Exception as e:
            result={"config_id":row["config_id"],"board":row["board"],"player_count":row["player_count"],
              "seed":seed,"first_player_index":i%row["player_count"],"starting_positions":row["positions"],
              "ai_profile":"mixed_hard_personalities","status":"failed","error":f"{type(e).__name__}: {e}"[:2500]}
            print(f"{row['config_id']} seed {seed} failed: {result['error']}",flush=True)
        part.parent.mkdir(parents=True,exist_ok=True)
        with part.open("a",encoding="utf-8",newline="") as f:
            f.write(json.dumps(result,separators=(",",":"),sort_keys=True)+"\n")
            f.flush();os.fsync(f.fileno())
        print(f"{row['config_id']}: shard {start_index}-{end-1}; seed={seed}; {result['status']}",flush=True)
    return part

def merge_parts():
    parts=OUT/"parts"
    if not parts.exists(): return
    for part in sorted(parts.glob("part_*.jsonl")):
        if not part.is_file(): continue
        for line in part.read_text(encoding="utf-8").splitlines():
            if not line.strip(): continue
            item=json.loads(line)
            path=OUT/f"config_{item['config_id']}.jsonl"
            records=read_records(path)
            seed=int(item["seed"])
            old=records.get(seed)
            if old is None or old.get("status")!="complete" or item.get("status")=="complete":
                records[seed]=item
            write_records(path,records)
        part.unlink()
    try: parts.rmdir()
    except OSError: pass

def summarize():
    OUT.mkdir(parents=True,exist_ok=True)
    totals=defaultdict(lambda:{"games":0,"wins":0,"ties":0,"points":0})
    configurations=defaultdict(lambda:{"games":0,"wins":0,"ties":0,"points":0})
    personalities=defaultdict(lambda:{"games":0,"wins":0,"ties":0,"points":0,"rank":0})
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
                key=(g["config_id"],g["board"],g["player_count"],"|".join(g["starting_positions"]),p["color"])
                z=configurations[key]
                z["games"]+=1;z["points"]+=p["points"]
                if g["winner_color"]==p["color"]:z["wins"]+=1
                elif g["winner_color"]=="TIE":z["ties"]+=1
                q=personalities[(p["ai_profile"],g["board"],g["player_count"])]
                q["games"]+=1;q["points"]+=p["points"];q["rank"]+=p["rank"]
                if g["winner_color"]==p["color"]:q["wins"]+=1
                elif g["winner_color"]=="TIE":q["ties"]+=1
    with (OUT/"position_summary.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(["board","player_count","team_color","games","wins","ties","win_rate_pct","average_points"])
        for (b,n,c),x in sorted(totals.items()):
            w.writerow([b,n,c,x["games"],x["wins"],x["ties"],round(100*x["wins"]/x["games"],2),round(x["points"]/x["games"],3)])
    with (OUT/"configuration_summary.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(["config_id","board","player_count","starting_positions","position_color","games","wins","ties","win_rate_pct","average_points"])
        for (config_id,b,n,positions,color),x in sorted(configurations.items()):
            w.writerow([config_id,b,n,positions,color,x["games"],x["wins"],x["ties"],round(100*x["wins"]/x["games"],2),round(x["points"]/x["games"],3)])
    with (OUT/"personality_summary.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(["personality","board","player_count","games","wins","ties","win_rate_pct","average_points","average_rank"])
        for (profile,b,n),x in sorted(personalities.items()):
            w.writerow([profile,b,n,x["games"],x["wins"],x["ties"],round(100*x["wins"]/x["games"],2),round(x["points"]/x["games"],3),round(x["rank"]/x["games"],3)])
    return OUT/"position_summary.csv"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config-id");p.add_argument("--games-per-player",type=int,default=10);p.add_argument("--games-per-config",type=int);p.add_argument("--seed-offset",type=int,default=0)
    p.add_argument("--output-dir",default="results",help="Result directory, relative to repository root unless absolute")
    p.add_argument("--start-index",type=int,default=0);p.add_argument("--game-count",type=int)
    p.add_argument("--validate-only",action="store_true");p.add_argument("--summarize-only",action="store_true")
    p.add_argument("--no-resume",action="store_true")
    a=p.parse_args()
    global OUT
    output=Path(a.output_dir)
    OUT=output if output.is_absolute() else ROOT/output
    if a.summarize_only: merge_parts(); print(summarize());return
    if a.games_per_config is None and not 1<=a.games_per_player<=10:p.error("--games-per-player must be 1..10")
    if a.games_per_config is not None and a.games_per_config<1:p.error("--games-per-config must be >= 1")
    if a.seed_offset<0:p.error("--seed-offset must be >= 0")
    rows=schedule();app=app_module();print(f"Validated {len(rows)} configurations / {validate(rows,app,a.games_per_config)} games at requested run size")
    if a.validate_only:return
    selected=[r for r in rows if not a.config_id or r["config_id"]==a.config_id]
    if not selected:p.error("Unknown configuration ID")
    # Benchmark records are kept in Git, not inserted into production Supabase history.
    app.save_configured_log=lambda *args,**kwargs:None
    for r in selected: print("Saved",run_one(app,r,a.games_per_player,not a.no_resume,a.start_index,a.game_count,a.seed_offset,a.games_per_config))
    print("Summary:",summarize())

if __name__=="__main__":main()
