"""Mask method names and deduplicate identical questions within a scenario."""
import csv
import sys
REVISED="--revised" in sys.argv or "--repeat" in sys.argv
import json
from math import comb
from pathlib import Path
from random import Random
from causal_trial import CASES, PREFIX


def read():
    arms={}
    for arm in ("ADE" if REVISED else "ABC"):
        rows=sorted(map(json.loads,Path("docs/causal-"+PREFIX+arm+".jsonl").read_text(encoding="utf8").splitlines()),key=lambda r:r["id"])
        if [r["id"] for r in rows]!=list(range(len(CASES))):
            raise ValueError("incomplete trial")
        arms[arm]=rows
    return arms


def mask(arms):
    unique=sorted({(r["id"],r[key]) for rows in arms.values() for r in rows
                   for key in ("question","draft") if r[key]})
    Random(4291).shuffle(unique)
    return {str(i):item for i,item in enumerate(unique,1)}


def report(arms,items,ratings):
    if ratings.keys()!=items.keys() or any(type(g)!=int or g not in (0,1,2) for g in ratings.values()):
        raise ValueError("missing ratings")
    scores={items[k]:v for k,v in ratings.items()}
    useful={}
    for arm,rows in arms.items():
        print(arm,"calls tokens errors matches",sum(r["calls"] for r in rows),sum(r["tokens"] for r in rows),
              sum("error" in r for r in rows),sum(bool(r["memory"]) for r in rows))
        for key in ("draft","question"):
            grades={r["id"]:scores[r["id"],r[key]] for r in rows if r[key]}
            print(key,"useful partial unsupported absent controls",*[list(grades.values()).count(i) for i in (2,1,0)],
                  len(rows)-len(grades),sum(k>=14 for k in grades),grades)
            useful[arm]={i for i,v in grades.items() if v==2}
    for a,b in (("ED","DA","EA") if REVISED else ("CB","BA","CA")):
        wins=len(useful[a]-useful[b])
        losses=len(useful[b]-useful[a])
        n=wins+losses
        print(a,b,wins,losses,min(1,2*sum(comb(n,i) for i in range(min(wins,losses)+1))/2**n))


if __name__=="__main__":
    arms=read()
    items=mask(arms)
    base="docs/causal-"+(PREFIX or ("revised-" if REVISED else ""))
    path=Path(base+"ratings.json")
    if path.exists():
        report(arms,items,json.loads(path.read_text(encoding="utf-8-sig")))
    else:
        with open(base+"review.csv","w",newline="",encoding="utf8") as out:
            writer=csv.writer(out)
            writer.writerow(["key","source","target","prior","question","grade"])
            for k,(i,q) in items.items():
                a,b,*prior=CASES[i]
                writer.writerow([k,a,b," ".join(prior),q,""])
                print(k,i,q)
