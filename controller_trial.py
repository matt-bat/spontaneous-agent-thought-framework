from abplus import trial, avg, F, Candidate, ARMS, allow
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from statistics import median, mean
from pathlib import Path
from random import Random
import json

ARMS_TEST = "CDHBX"


def interval(groups):
    rng = Random(51)
    values = sorted(mean(sum(rng.choices(g,k=len(g)))/len(g) for g in groups)
                    for _ in range(3000))
    return values[75],values[-76]


def live():
    from energy_wave import ControlledWeb
    from benchmark import graphs
    base = graphs()["weighted"]
    rows = [json.loads(line) for line in Path("docs/controller-live.jsonl").read_text().splitlines()]
    ratings = json.loads(Path("docs/controller-review.json").read_text())
    for a in ARMS_TEST:
        graph = ControlledWeb(base) if a=="X" else Candidate(base,ARMS[a])
        scores = [0.,0.,0.]
        for start in sorted(base.nodes):
            for dest,p in graph.probabilities([start],allow).items():
                row, = [r for r in rows if r["facts"]==[start,dest]]
                assert not row.get("error")
                if row["accepted"]:
                    g,u = ratings[start+" "+dest]
                    for i,v in enumerate([1,g==2,g==u==2]):
                        scores[i] += p*v/len(base.nodes)
        print(a,scores)


if __name__=="__main__":
    path = Path("docs/controller-trial.json")
    if not path.exists():
        with ProcessPoolExecutor(4) as pool:
            data = list(pool.map(trial,[(f,15001+j*100+i,ARMS_TEST)
                    for j,f in enumerate(F) for i in range(32)]))
        path.write_text(json.dumps(data))
    rows = [r for r in json.loads(path.read_text()) if r["family"]!="null"]
    print(Counter(x for r in rows for x in r["depth"]),Counter(x for r in rows for x in r["stop"]))
    for a in ARMS_TEST:
        groups = [[avg(r,"X")-avg(r,a) for r in rows if r["family"]==f] for f in F[:-1]]
        print(a,mean(avg(r,a) for r in rows),median(v[2] for r in rows for v in r["values"][a]),
              interval(groups),mean(groups[-1]))
    if Path("docs/controller-review.json").exists():
        live()

