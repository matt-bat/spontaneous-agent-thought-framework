"""Direct text transfer check. The graph builder only receives anonymous texts."""
import argparse
import json
from math import fsum
from pathlib import Path
from random import Random
import tempfile
from threading import Event

from adaptive_wave import AdaptiveWeb, Profile
from cognition import Fact, Request
from local_model import LocalEvaluator, unit
from memory import arrange
from thought_layer import Web, Node, Link
from wave_fixtures import TRANSFER
from wave_study import compare, allow
from worker import Budget, Limits, State


def cases():
    items = [(group,text) for group,values in TRANSFER.items() for text in values]
    Random(250).shuffle(items)
    texts = {f"f{i:02d}":text for i,(_,text) in enumerate(items)}
    return texts,dict(zip(texts,[group for group,_ in items]))


def embed(texts,model):
    result = {}
    for start in range(0,len(texts),8):
        keys = list(texts)[start:start+8]
        reply = model.call("embed",{"model":"all-minilm:22m","input":[texts[k] for k in keys],
                                    "truncate":False},512*len(keys))
        for k,v in zip(keys,reply["embeddings"],strict=True):
            result[k] = unit(v)
    return result


def semantic_graph(texts,vectors):
    nodes = [Node(k,k,None,(0,0,0),text=text) for k,text in texts.items()]
    edges = {}
    for a,v in vectors.items():
        scored = [(fsum(x*y for x,y in zip(v,w,strict=True)),b)
                  for b,w in vectors.items() if b!=a]
        for value,b in sorted(scored,reverse=True)[:8]:
            first,second = sorted((a,b))
            label = first+"-"+second
            edges[label] = Link(first,second,label,min(1,max(0,value)))
    return Web(nodes,list(edges.values()))


def evaluate(texts,gold,web,profiles,model):
    modes = {k:AdaptiveWeb(web,p) for k,p in profiles.items()}
    modes["weighted"] = AdaptiveWeb(web,Profile(0,0,0))
    modes["legacy"] = arrange(web)
    result = compare(web,gold,profiles)
    distributions = {mode:{k:g.probabilities([k],allow) for k in texts} for mode,g in modes.items()}
    distributions["uniform"] = {}
    distributions["cosine_top1"] = {}
    for a in texts:
        links = web.edges[a]
        distributions["uniform"][a] = {k:1/len(links) for k,_,_ in sorted(links)}
        distributions["cosine_top1"][a] = {max(links,key=lambda e:e[2].confidence)[0]:1.}
    for mode,dist in distributions.items():
        result[mode] = sum(p for a in texts for b,p in dist[a].items()
                           if gold[a]==gold[b])/len(texts)
    # One origin per mechanism, fixed before looking at any outcomes.
    starts = [next(k for k in texts if gold[k]==group) for group in TRANSFER]
    choices = {}
    for a in starts:
        choices[a] = {}
        for mode,dist in distributions.items():
            weights = dist[a]
            choices[a][mode] = Random(7).choices(list(weights),list(weights.values()))[0]
    pairs = sorted({(a,b) for a in starts for b in choices[a].values()})
    Random(101).shuffle(pairs)
    rows = []
    for a,b in pairs:
        row = dict(origin=a,target=b,matched=gold[a]==gold[b],accepted=False)
        start = model.budget.reported
        judge = LocalEvaluator(model.budget,[],sources=[texts[a],texts[b]])
        try:
            answer = judge.consider(Request((Fact("source",texts[a]),Fact("target",texts[b])),()))
            if answer.candidate and not answer.contradiction:
                row.update(accepted=True,question=answer.candidate)
            else:
                row["reason"] = judge.reason
        except ValueError as exc:
            row["error"] = str(exc)[:100]
        row["tokens"] = model.budget.reported-start
        rows.append(row)
        print(a,b,row.get("question",row.get("reason",row.get("error"))),flush=True)
    return {"mass":result,"choices":choices,"pairs":rows,
            "reported":model.budget.reported,"reserved":model.budget.tokens}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    profiles = {k:Profile(**v) for k,v in json.loads(args.config.read_text()).items()}
    texts,gold = cases()
    with tempfile.TemporaryDirectory() as d, args.output.open("x") as output:
        state = State(Path(d)/"bench.sqlite3")
        limits = Limits(tokens=225280,daily=225280,calls=120,seconds=900)
        model = LocalEvaluator(Budget(state,state.claim(limits,False),limits,Event()),[])
        vectors = embed(texts,model)
        web = semantic_graph(texts,vectors)
        data = evaluate(texts,gold,web,profiles,model)
        data["edges"] = [[e.a,e.b,e.confidence] for k in web.nodes
                         for b,_,e in web.edges[k] if k<b]
        json.dump(data,output,indent=2)
        print(data["mass"])
