from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import subprocess, sys, time, json
ROOT=Path(__file__).resolve().parents[1]
RUNNER=ROOT/'run_benchmark.py'
OUT=Path(__file__).resolve().parent/'results'
SEEDS=list(range(20261421,20261471))
JOBS=[(seed,ver) for seed in SEEDS for ver in ('v28','v29') if not (seed==20261421 and (OUT/f'{ver}_{seed}.json').exists())]
start=time.time(); done=0; errors=[]
def one(job):
    seed,ver=job; dest=OUT/f'{ver}_{seed}.json'
    cmd=[sys.executable,str(RUNNER),'--version',ver,'--seed',str(seed),'--out',str(dest)]
    cp=subprocess.run(cmd,capture_output=True,text=True,cwd=ROOT/'source')
    if cp.returncode:
        return (seed,ver,False,cp.stderr[-2000:])
    return (seed,ver,True,cp.stdout.strip())
with ThreadPoolExecutor(max_workers=4) as pool:
    futs=[pool.submit(one,j) for j in JOBS]
    for f in as_completed(futs):
        res=f.result(); done+=1
        if not res[2]: errors.append(res)
        if done%10==0 or done==len(JOBS):
            print(f'completed {done}/{len(JOBS)} jobs; errors={len(errors)}; elapsed={time.time()-start:.1f}s',flush=True)
if errors:
    (OUT/'errors.json').write_text(json.dumps(errors,indent=2))
print(json.dumps({'jobs':len(JOBS),'completed':done,'errors':len(errors),'elapsed_seconds':round(time.time()-start,1),'error_details':errors[:5]},indent=2))
