"""Fixed-budget proposal comparison on the held-out text graph."""
import argparse
import json
from pathlib import Path
from random import Random
import tempfile
from threading import Event

from cognition import Fact, Request
from local_model import LocalEvaluator
from worker import Budget, Limits, State
from cross_study import NEW
from memory import arrange
from thought_layer import Web, Node, Link
from wave_cross import CrossWave
from adaptive_wave import Profile


def views(data):
    entries = [(k,t) for k,group in NEW.items() for t in group]
    Random(250).shuffle(entries)
    texts = {f"f{i:02d}":t for i,(_,t) in enumerate(entries)}
    gold = dict(zip(texts,[k for k,_ in entries]))
    assert gold == data["labels"]
    web = Web([Node(k,k,None,(0,0,0),text=t) for k,t in texts.items()],
              [Link(a,b,a+"-"+b,c) for a,b,c,_ in data["edges"]])
    pairs = {(a,b):s for a,b,_,s in data["edges"]}
    return texts,gold,{"legacy":arrange(web),"semantic":CrossWave(web,pairs,Profile(0,0,0),32),
                       "cross":CrossWave(web,pairs,Profile(8,8,0),8)},pairs


def collect(data):
    texts,gold,methods,similarity = views(data)
    origins = [next(k for k in texts if gold[k]==group) for group in NEW]
    choices = {}
    for a in origins:
        choices[a] = {}
        for name,g in methods.items():
            probs = g.probabilities([a],lambda p:True)
            choices[a][name] = Random(7).choices(list(probs),list(probs.values()))[0]
        neighbors = sorted({k for k,_,_ in methods["legacy"].edges[a]})
        choices[a]["nearest"] = max(neighbors,key=lambda b:similarity[tuple(sorted((a,b)))])
        choices[a]["uniform"] = Random(7).choices(neighbors)[0]
    pairs = sorted({(a,b) for a in origins for b in choices[a].values()})
    Random(101).shuffle(pairs)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        state = State(Path(tmp)/"bench.db")
        caps = Limits(tokens=3584,daily=3584*len(pairs),seconds=60,calls=2,cycles=1)
        for a,b in pairs:
            owner = state.claim(caps,False)
            budget = Budget(state,owner,caps,Event())
            model = LocalEvaluator(budget,[],sources=[texts[a],texts[b]])
            row = dict(origin=a,target=b,matched=gold[a]==gold[b],accepted=False)
            try:
                decision = model.consider(Request((Fact("source",texts[a]),Fact("target",texts[b])),()))
                if decision.candidate and not decision.contradiction:
                    row.update(accepted=True,question=decision.candidate)
                else:
                    row["reason"] = model.reason
            except (RuntimeError,ValueError,OSError) as exc:
                row["error"] = str(exc)[:90]
            finally:
                with state.write() as db:
                    db.execute("UPDATE worker SET owner='',expires=0 WHERE owner=?",(owner,))
            row.update(reported=budget.reported,reserved=budget.tokens)
            rows.append(row)
    return {"choices":choices,"pairs":rows}


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    with args.output.open("x") as f:
        json.dump(collect(json.loads(args.input.read_text())),f,indent=2)
