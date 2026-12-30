"""Paired A/B/n trial. Run dev before confirm. No labels enter routing."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from random import Random
from statistics import mean
from time import perf_counter_ns
import json, sys
from adaptive_wave import AdaptiveWeb, TUNED
from energy_wave import EnergyWeb, ControlledWeb
from wave_fixtures import fixture, FAMILIES
from thought_layer import Web

F = (*FAMILIES, "flat", "inverted", "null")
# depth, fraction of transport confidence retained, prior temperature
ARMS = {"A":None,"B":(4,1,1),"C":(1,1,1),"D":(2,1,1),
        "E":(2,0,1),"F":(2,.25,.7),"G":(4,.25,.7),"H":(2,.25,1),
        "I":(2,1,.7)}

class Candidate(EnergyWeb):
    def __init__(self,base,config):
        super().__init__(base)
        self.depth, trust, self.temp = config
        self.routes = {k:[(d,r,.65+trust*(c-.65)) for d,r,c in rows]
                       for k,rows in self.routes.items()}

    def pulse(self, paths, guard):
        return super().pulse(paths,guard,depth=self.depth)

    def wave(self, paths, guard, *, temperature=1., seed_mode=False):
        return super().wave(paths,guard,temperature=temperature*self.temp,seed_mode=seed_mode)

def build(family,seed):
    stress = family in ("flat","inverted")
    web,gold = fixture("overlap" if stress else family,seed,large=seed%4==0)
    if stress:
        web = Web(list(web.nodes.values()),[replace(e,confidence=.65 if family=="flat"
                else 1-e.confidence) for a in web.nodes for b,_,e in web.edges[a] if a<b])
    return web,gold

def allow(path):
    return True

def trial(case):
    family,seed,arms = case
    base,gold = build(family,seed)
    rng = Random(seed+100)
    starts = rng.sample(sorted(gold),8)
    models = {a:AdaptiveWeb(base,TUNED) if a=="A" else EnergyWeb(base) if a=="B"
              else ControlledWeb(base) if a=="X" else Candidate(base,ARMS[a]) for a in arms}
    values = {a:[] for a in arms}
    order = list(arms)
    for start in starts:
        rng.shuffle(order)
        for a in order:
            t = perf_counter_ns()
            probs = models[a].probabilities([start],allow)
            us = (perf_counter_ns()-t)/1000
            assert not probs or abs(sum(probs.values())-1)<1e-9
            mass = sum(p for k,p in probs.items() if gold[k]==gold[start])
            diverse = sum(p*(1-p) for p in probs.values())
            values[a].append([mass,diverse,us])
    record = dict(family=family,seed=seed,starts=starts,values=values)
    if "X" in models:
        pulses = [models["X"].pulse([(k,)],allow) for k in starts]
        record["depth"] = [len(p.fronts) for p in pulses]
        record["stop"] = [p.stop_reason for p in pulses]
    return record

def avg(row,a,i=0):
    return mean(x[i] for x in row["values"][a])

def summary(data):
    return {a:[mean(avg(r,a) for r in data if r["family"]==f) for f in F]
            for a in data[0]["values"]}

def choose(data):
    table = summary(data)
    # Equal weight for six structured conditions. Require diversity >=90% of B
    # and inverted confidence no worse than A by more than 0.25 percentage points.
    diversity = {a:mean(avg(r,a,1) for r in data if r["family"]!="null") for a in table}
    ok = [a for a in table if diversity[a]>=.9*diversity["B"]
          and table[a][-2]>=table["A"][-2]-.0025]
    for a,v in table.items():
        print(a,round(mean(v[:-1])*100,3),round(diversity[a],4),round(v[-2]*100,3),a in ok)
    return max(ok,key=lambda a:mean(table[a][:-1]))

if __name__=="__main__":
    stage = sys.argv[1]
    if stage=="dev":
        arms,start,n = list(ARMS),6001,12
    elif stage=="confirm":
        winner = choose(json.loads(Path("dev.json").read_text()))
        arms,start,n = sorted({"A","B",winner}),8001,48
    else:
        raise ValueError(stage)
    with ProcessPoolExecutor(4) as pool:
        data = list(pool.map(trial,[(f,start+100*j+i,arms)
                    for j,f in enumerate(F) for i in range(n)]))
    Path(stage+".json").write_text(json.dumps(data))
    if stage=="dev":
        print("Selected",choose(data))
    else:
        print(summary(data))
