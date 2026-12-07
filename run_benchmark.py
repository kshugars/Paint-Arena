import argparse, json, os, random, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'source'
sys.path.insert(0, str(SOURCE))

p = argparse.ArgumentParser()
p.add_argument('--version', choices=['v28','v29'], required=True)
p.add_argument('--seed', type=int, required=True)
p.add_argument('--out', required=True)
a = p.parse_args()

# Keep the assignment identical across the two versions for every seed.
rng = random.Random(a.seed ^ 0x5A17)
colors = ['red','blue','yellow','green']
rng.shuffle(colors)
profiles = ['aggressive','strategic','balanced','balanced']
rng.shuffle(profiles)

if a.version == 'v28':
    import paint_arena_competitive_v28 as ai
    assert abs(ai.get_risk_penalty() - 1.0) < 1e-12
else:
    import paint_arena_competitive_v29 as ai
    assert abs(ai.get_risk_penalty() - 1.0) < 1e-12

started = time.time()
result = ai.play_game(colors=tuple(colors), profile_names=tuple(profiles), seed=a.seed)
standings = result.get('standings')
if not standings:
    raise RuntimeError(f'No standings returned; keys={list(result)}')
rows=[]
for row in standings:
    rows.append({
        'player': row.get('player'),
        'profile': row.get('profile'),
        'rank': row.get('rank'),
        'points': row.get('points'),
        'energy': row.get('energy', row.get('ending_energy')),
        'track_tiebreak': row.get('track_tiebreak')
    })
rounds = result.get('rounds')
if isinstance(rounds, list):
    round_count = len(rounds)
else:
    round_count = rounds
out = {
    'seed': a.seed,
    'version': a.version,
    'colors': colors,
    'profile_names': profiles,
    'winner': result.get('winner'),
    'rounds': round_count,
    'standings': rows,
    'elapsed_seconds': round(time.time()-started, 3)
}
Path(a.out).write_text(json.dumps(out, indent=2))
print(json.dumps({'seed':a.seed,'version':a.version,'winner':out['winner'],'rounds':round_count,'elapsed_seconds':out['elapsed_seconds']}))
