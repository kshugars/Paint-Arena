from pathlib import Path
import json, csv, statistics, math
ROOT=Path(__file__).resolve().parent
R=ROOT/'results'
seeds=range(20261421,20261471)
rows=[]; games=[]; missing=[]; errors=[]
for seed in seeds:
    pair={}
    for ver in ('v28','v29'):
        p=R/f'{ver}_{seed}.json'
        if not p.exists(): missing.append((seed,ver)); continue
        d=json.loads(p.read_text()); pair[ver]=d
        if d.get('rounds') != 8: errors.append((seed,ver,'rounds',d.get('rounds')))
    if len(pair)!=2: continue
    a,b=pair['v28'],pair['v29']
    if a['colors'] != b['colors'] or a['profile_names'] != b['profile_names']:
        errors.append((seed,'pair','assignment mismatch'))
    def index(d): return {x['player']:{**x, '_derived_rank':i+1} for i,x in enumerate(d['standings'])}
    aa,bb=index(a),index(b)
    if set(aa)!=set(bb): errors.append((seed,'pair','player mismatch')); continue
    for player in aa:
        x,y=aa[player],bb[player]
        if x.get('profile') != y.get('profile'): errors.append((seed,player,'profile mismatch'))
        rows.append({'seed':seed,'player':player,'profile':x.get('profile'),'v28_rank':x['_derived_rank'],'v29_rank':y['_derived_rank'],'rank_delta_v29_minus_v28':y['_derived_rank']-x['_derived_rank'],'v28_points':x.get('points'),'v29_points':y.get('points'),'points_delta':y.get('points',0)-x.get('points',0),'v28_energy':x.get('energy'),'v29_energy':y.get('energy'),'energy_delta':y.get('energy',0)-x.get('energy',0),'v28_win':a.get('winner')==player,'v29_win':b.get('winner')==player})
    games.append({'seed':seed,'v28_winner':a.get('winner'),'v29_winner':b.get('winner'),'winner_changed':a.get('winner')!=b.get('winner'),'v28_mean_points':sum(x['points'] for x in a['standings'])/4,'v29_mean_points':sum(x['points'] for x in b['standings'])/4,'mean_points_delta':(sum(x['points'] for x in b['standings'])-sum(x['points'] for x in a['standings']))/4,'v28_mean_energy':sum(x['energy'] for x in a['standings'])/4,'v29_mean_energy':sum(x['energy'] for x in b['standings'])/4,'mean_energy_delta':(sum(x['energy'] for x in b['standings'])-sum(x['energy'] for x in a['standings']))/4})

n=len(games); pd=[x['points_delta'] for x in rows]; ed=[x['energy_delta'] for x in rows]
rank_up=sum(x['rank_delta_v29_minus_v28']<0 for x in rows); rank_down=sum(x['rank_delta_v29_minus_v28']>0 for x in rows); rank_same=sum(x['rank_delta_v29_minus_v28']==0 for x in rows)
point_up=sum(x>0 for x in pd); point_down=sum(x<0 for x in pd); point_tie=sum(x==0 for x in pd)
mean=sum(pd)/len(pd); sd=statistics.stdev(pd); se=sd/math.sqrt(len(pd)); ci=(mean-1.96*se,mean+1.96*se)
# Pairwise seat-level win discordance; ties are not expected but handle safely.
v28_only=sum(x['v28_win'] and not x['v29_win'] for x in rows)
v29_only=sum(x['v29_win'] and not x['v28_win'] for x in rows)
profiles={}
for profile in sorted(set(x['profile'] for x in rows)):
    subset=[x for x in rows if x['profile']==profile]
    profiles[profile]={'player_seed_comparisons':len(subset),'v29_mean_points_delta':round(sum(x['points_delta'] for x in subset)/len(subset),4),'points_up_down_tied':[sum(x['points_delta']>0 for x in subset),sum(x['points_delta']<0 for x in subset),sum(x['points_delta']==0 for x in subset)],'v29_mean_energy_delta':round(sum(x['energy_delta'] for x in subset)/len(subset),4),'rank_improved_worsened_same':[sum(x['rank_delta_v29_minus_v28']<0 for x in subset),sum(x['rank_delta_v29_minus_v28']>0 for x in subset),sum(x['rank_delta_v29_minus_v28']==0 for x in subset)],'v28_wins':sum(x['v28_win'] for x in subset),'v29_wins':sum(x['v29_win'] for x in subset)}
summary={'benchmark':'v2.8 vs corrected v2.9','seeds':[20261421,20261470],'matched_seed_pairs':n,'games_per_version':n,'total_games':2*n,'all_games_eight_rounds':not errors and not missing,'missing_runs':missing,'validation_errors':errors,'v28_mean_points_per_player':round(sum(x['v28_points'] for x in rows)/len(rows),4),'v29_mean_points_per_player':round(sum(x['v29_points'] for x in rows)/len(rows),4),'mean_points_delta_per_player':round(mean,4),'paired_player_point_delta_95pct_normal_ci':[round(ci[0],4),round(ci[1],4)],'points_up_down_tied':[point_up,point_down,point_tie],'v28_mean_ending_energy':round(sum(x['v28_energy'] for x in rows)/len(rows),4),'v29_mean_ending_energy':round(sum(x['v29_energy'] for x in rows)/len(rows),4),'mean_ending_energy_delta':round(sum(ed)/len(ed),4),'rank_improved_worsened_same':[rank_up,rank_down,rank_same],'winner_changed_games':sum(x['winner_changed'] for x in games),'winner_same_games':sum(not x['winner_changed'] for x in games),'paired_seat_win_discordance_v28_only_v29_only':[v28_only,v29_only],'profile_results':profiles,'v28_winner_profiles':{},'v29_winner_profiles':{}}
for ver,key in [('v28','v28_winner'),('v29','v29_winner')]:
    d={}
    for g in games:
        winner=g[key]
        profile=next(x['profile'] for x in rows if x['seed']==g['seed'] and x['player']==winner)
        d[profile]=d.get(profile,0)+1
    summary[f'{ver}_winner_profiles']=d
with (ROOT/'player_results.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
with (ROOT/'game_summary.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(games[0])); w.writeheader(); w.writerows(games)
(ROOT/'summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
