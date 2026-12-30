"""Development-only tuning and separately invoked, frozen-profile evaluation."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
from random import Random
from statistics import mean
from time import perf_counter

from adaptive_wave import AdaptiveWeb, Profile
from memory import arrange
from wave_fixtures import fixture, FAMILIES, DEV, TEST

STEPS = [2,4,8,12,16,20,24,32]
STRENGTH = [1,2,4,8,12,16]
OVERLAP = [0,2,5,10,20,32]


def allow(path):
    return True


def mass(g,labels):
    return mean(sum(p for b,p in g.probabilities([a],allow).items() if labels[a]==labels[b])
                for a in g.nodes)


def uniform(g,labels):
    hits = []
    for a in g.nodes:
        targets = {k for k,_,_ in g.edges.get(a,())}
        hits.append(sum(labels[k]==labels[a] for k in targets)/max(1,len(targets)))
    return mean(hits)


def tune():
    profiles = [Profile(0,0,c) for c in OVERLAP]
    profiles += [Profile(n,w,c) for n in STEPS for w in STRENGTH for c in OVERLAP]
    scores = {p:[] for p in profiles}
    for family in FAMILIES:
        for seed in DEV:
            g,labels = fixture(family,seed)
            for n in [0,*STEPS]:
                moving = AdaptiveWeb(g,Profile(n,0,0))
                for p in profiles:
                    if p.steps == n:
                        moving.profile = p
                        scores[p].append(mass(moving,labels))
    winners = {}
    for name, filt in [("spatial",lambda p:p.steps>0 and not p.overlap),
                       ("structural",lambda p:not p.steps),
                       ("hybrid",lambda p:p.steps>0)]:
        best = max(filter(filt,profiles),key=lambda p:mean(scores[p]))
        winners[name] = asdict(best)
        print(name,best,round(mean(scores[best]),5))
    return winners


def compare(g,labels,profiles):
    row = {"n":len(g.nodes),"uniform":uniform(g,labels)}
    start = perf_counter()
    row["legacy"] = mass(arrange(g),labels)
    row["legacy_ms"] = 1000*(perf_counter()-start)
    for mode,p in dict(weighted=Profile(0,0,0),**profiles).items():
        start = perf_counter()
        wave = AdaptiveWeb(g,p)
        row[mode] = mass(wave,labels)
        row[mode+"_ms"] = 1000*(perf_counter()-start)
    return row


def interval(deltas):
    rng = Random(421)
    samples = sorted(sum(rng.choices(deltas,k=len(deltas)))/len(deltas) for _ in range(10000))
    return [samples[249],samples[9749]]


def summary(rows):
    metrics = {k:mean(row[k] for row in rows) for k in
               ["uniform","weighted","legacy","structural","spatial","hybrid"]}
    for mode in ["weighted","legacy","structural","uniform"]:
        differences = [r["hybrid"]-r[mode] for r in rows]
        metrics["vs_"+mode] = {"wins":sum(x>1e-9 for x in differences),
                                "difference":mean(differences),"ci":interval(differences)}
    return metrics


def study(profiles):
    results = {}
    for family in (*FAMILIES,"null"):
        rows = [dict(seed=s,**compare(*fixture(family,s),profiles)) for s in TEST]
        results[family] = {"summary":summary(rows),"graphs":rows}
        print(family,json.dumps(results[family]["summary"]))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("--evaluate",type=Path)
    args = parser.parse_args()
    if args.evaluate:
        profiles = {k:Profile(**v) for k,v in json.loads(args.config.read_text()).items()}
        data = study(profiles)
    else:
        data = tune()
    with (args.evaluate or args.config).open("x") as f:
        json.dump(data,f,indent=2)
