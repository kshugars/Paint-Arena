import json
import run_corrected_10_agent_tournament as t
x={a:{'bid':[],'plan':[]} for a in t.AGENTS}
r=t.run_game(('Aggressive','Strategic','Balanced','Ledger (Claude)'),'Bloom',2,202612070222,x)
print(json.dumps(r,sort_keys=True))
