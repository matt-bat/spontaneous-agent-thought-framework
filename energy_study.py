"""Paired starts. Parallelize independent graphs, keep each pulse serial here."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from random import Random
from dataclasses import replace
from thought_layer import Web
from statistics import mean

from adaptive_wave import AdaptiveWeb, TUNED
from energy_wave import EnergyWeb
from wave_fixtures import fixture, FAMILIES


class Single(EnergyWeb):
    def pulse(self, paths, guard):
        return super().pulse(paths, guard, depth=1)


def evaluate(case):
    family, seed = case
    stress = family in ("flat", "misleading")
    base, labels = fixture("overlap" if stress else family, seed, large=seed % 4 == 0)
    if stress:
        base = Web(list(base.nodes.values()), [
            replace(edge, confidence=.65 if family == "flat" else 1-edge.confidence)
            for a in base.nodes for b,_,edge in base.edges[a] if a < b])
    a, b = AdaptiveWeb(base,TUNED), EnergyWeb(base,parallel=False)
    single = Single(base,parallel=False)
    starts = Random(seed+91).sample(sorted(labels),8)
    def score(graph, key):
        probs = graph.probabilities([key], lambda p: True)
        return sum(v for k,v in probs.items() if labels[k] == labels[key])
    scores = [[k,score(a,k),score(b,k)] for k in starts]
    return dict(seed=seed,n=len(labels),starts=scores,
                single=mean(score(single,k) for k in starts), adaptive=mean(x for _,x,y in scores), energy=mean(y for _,x,y in scores))


if __name__ == "__main__":
    data = {}
    with ProcessPoolExecutor(4) as pool:
        for family in (*FAMILIES,"null","flat","misleading"):
            start = 5101 if family in ("flat","misleading") else 5001
            rows = list(pool.map(evaluate,[(family,i) for i in range(start,start+40)]))
            data[family] = rows
            print(family,mean(r["adaptive"] for r in rows),mean(r["energy"] for r in rows),
                  sum(r["energy"]>r["adaptive"] for r in rows),mean(r["single"] for r in rows),sum(r["energy"]>r["single"] for r in rows),flush=True)
    Path("docs/energy-study.json").write_text(json.dumps(data,indent=2))

