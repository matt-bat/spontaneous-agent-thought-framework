"""Generate a masked rating sheet or summarize a completed one."""
import csv
import json
from pathlib import Path
from random import Random
from math import comb
from discovery_trial import CASES,PREFIX
from discovery import flexible_bridge


def load():
    data={}
    for mode in ("baseline","discover"):
        path=Path("docs/discovery-"+PREFIX+mode+".jsonl")
        rows=list(map(json.loads,path.read_text(encoding="utf8").splitlines()))
        if sorted(r["id"] for r in rows)!=list(range(len(CASES))):
            raise ValueError("Missing or repeated trial")
        if mode=="discover":
            for r in rows:
                a,b,*prior=CASES[r["id"]]
                if "C" in r["accepted"] and not flexible_bridge(a,b,r,prior):
                    r["accepted"].append("E")
        data[mode]=rows
    return data


def masked(data):
    items=sorted({(r["id"],r["question"]) for rows in data.values() for r in rows if r["question"]})
    Random(17091).shuffle(items)
    return {str(i):v for i,v in enumerate(items,1)}


def export(items):
    with open("docs/discovery-"+PREFIX+"review.csv","w",encoding="utf8",newline="") as out:
        w=csv.writer(out)
        w.writerow(("key","source","target","prior","question","grade"))
        for k,(i,q) in items.items():
            a,b,*prior=CASES[i]
            w.writerow((k,a,b," ".join(prior),q,""))
            print(k,i,q)


def report(data,items,grades):
    if grades.keys()!=items.keys() or any(type(v)!=int or v not in (0,1,2) for v in grades.values()):
        raise ValueError("Invalid grades")
    scores={items[k]:g for k,g in grades.items()}
    hits={}
    for mode,rows in data.items():
        print(mode,"calls tokens errors",sum(r["calls"] for r in rows),sum(r["tokens"] for r in rows),sum("error" in r for r in rows))
        for arm in ("AB" if mode=="baseline" else "CDE"):
            selected={r["id"]:scores[r["id"],r["question"]] for r in rows if arm in r["accepted"]}
            hits[arm]={k for k,v in selected.items() if v==2}
            print(arm,"useful partial unsupported withheld controls",*[list(selected.values()).count(k) for k in (2,1,0)],
                  len(CASES)-len(selected),sum(i>=14 for i in selected),sorted(selected.items()))
    for candidate in "DE":
      for a in "ABC":
        w=len(hits[candidate]-hits[a])
        l=len(hits[a]-hits[candidate])
        print(candidate,"vs",a,w,l,min(1,2*sum(comb(w+l,k) for k in range(min(w,l)+1))/2**(w+l)))


if __name__=="__main__":
    data=load()
    items=masked(data)
    path=Path("docs/discovery-"+PREFIX+"ratings.json")
    if path.exists():
        report(data,items,json.loads(path.read_text(encoding="utf-8-sig")))
    else:
        export(items)
