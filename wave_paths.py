"""Four-hop stress test. Use fresh seeds and report revisits separately."""
import json
from pathlib import Path
from random import Random
from statistics import mean

from adaptive_wave import AdaptiveWeb, Profile, TUNED
from thought_layer import Web
from memory import arrange
from wave_fixtures import fixture,FAMILIES
from wave_study import allow


class RevisitControl(AdaptiveWeb):
    wave = Web.wave


def walk(web, source, seed):
    path = [source]
    rng = Random(seed)
    for _ in range(4):
        probs = web.probabilities(path,allow)
        if not probs:
            break
        path.append(rng.choices(list(probs),list(probs.values()))[0])
    return path


def paths():
    rows = []
    for family in FAMILIES:
        for s in range(3001,3025):
            graph,gold = fixture(family,s)
            modes = {"legacy":arrange(graph),
                     "structural":AdaptiveWeb(graph,Profile(0,0,32)),
                     "no_refractory":RevisitControl(graph,TUNED),
                     "adaptive":AdaptiveWeb(graph,TUNED)}
            origins = Random(s).sample(sorted(graph.nodes),12)
            for name,g in modes.items():
                novel = repeats = done = 0
                for source in origins:
                    for seed in range(6):
                        route = walk(g,source,seed)
                        novel += len({k for k in route if gold[k]==gold[source]})-1
                        repeats += len(route)-len(set(route))
                        done += int(len(route)==5)
                rows.append(dict(family=family,seed=s,mode=name,new_relevant=novel/72,
                                 revisits=repeats/72,completion=done/72))
    return rows


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a new output name")
    records = paths()
    for mode in ("legacy","structural","no_refractory","adaptive"):
        print(mode,{k:mean(r[k] for r in records if r["mode"]==mode)
                    for k in ("new_relevant","revisits","completion")})
    with args.output.open("x") as f:
        json.dump(records,f,indent=2)
