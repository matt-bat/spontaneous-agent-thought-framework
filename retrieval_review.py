"""Prepare masked questions and compute paired comparisons after rating."""
import csv
import json
from math import comb
from pathlib import Path
from random import Random
from retrieval_trial import CASES,PREFIX
N=10 if PREFIX else 12
CONTROL=12 if PREFIX else 16

ROOT=Path("docs")


def load():
    arms={}
    for arm in "ABCDE":
        rows=sorted(map(json.loads,(ROOT/f"retrieval-{PREFIX}{arm}.jsonl").read_text(encoding="utf8").splitlines()),key=lambda r:r["id"])
        if [r["id"] for r in rows]!=list(range(len(CASES))):
            raise ValueError("incomplete panel")
        arms[arm]=rows
    for a,b in ("AC","BD","BE"):
        for x,y in zip(arms[a],arms[b]):
            if x["draft"]!=y["draft"] or x["memory"]!=y["memory"]:
                raise ValueError("replay mismatch")
    return arms


def mask(arms):
    unique=sorted({(r["id"],r["draft"]["question"]) for rows in arms.values() for r in rows
                   if r["draft"].get("question")})
    Random(920).shuffle(unique)
    return {str(i):v for i,v in enumerate(unique,1)}


def report(arms,items,ratings):
    if ratings.keys()!=items.keys() or any(type(v)!=int or v not in (0,1,2) for v in ratings.values()):
        raise ValueError("invalid ratings")
    marks={items[k]:v for k,v in ratings.items()}
    hits={}
    for arm,rows in arms.items():
        emitted={r["id"]:marks[r["id"],r["question"]] for r in rows if r["question"]}
        hits[arm]={i for i,v in emitted.items() if v==2}
        possible={r["id"] for r in rows if marks.get((r["id"],r["draft"].get("question")))==2}
        correct=[i for i,r in enumerate(rows[:N]) if r["memory"]=="review-"+CASES[i][2]]
        print(arm,"useful partial unsupported withheld controls",*[list(emitted.values()).count(j) for j in (2,1,0)],
              len(rows)-len(emitted),sum(i>=CONTROL for i in emitted),"useful lost",sorted(possible-hits[arm]))
        print("matched",correct,"unrelated matches",sum(bool(r["memory"]) for r in rows[N:CONTROL]),
              "calls tokens errors",sum(r["calls"] for r in rows),sum(r["tokens"] for r in rows),sum("error" in r for r in rows))
    for a,b in ("DA","BA","DC","CA","DB","EA","EB","ED"):
        w,l=len(hits[a]-hits[b]),len(hits[b]-hits[a])
        print(a,b,w,l,min(1,2*sum(comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l)))


if __name__=="__main__":
    arms=load()
    items=mask(arms)
    path=ROOT/f"retrieval-{PREFIX}ratings.json"
    if path.exists():
        report(arms,items,json.loads(path.read_text(encoding="utf-8-sig")))
    else:
        with (ROOT/f"retrieval-{PREFIX}review.csv").open("w",encoding="utf8",newline="") as out:
            writer=csv.writer(out)
            writer.writerow(["key","source","target","prior","question","grade"])
            for k,(i,q) in items.items():
                a,b,_,*prior=CASES[i]
                writer.writerow([k,a,b," ".join(prior),q,""])
                print(k,i,q)
