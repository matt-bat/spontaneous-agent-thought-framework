"""Shuffle and deduplicate proposals for review without arm names."""
from pathlib import Path
import sys
import json
import random
from math import comb

def load(holdout=False,repeat=False):
    runs={}
    files = ("RF" if holdout else "AG") if repeat else ("RE" if holdout else "AC")
    for name,base in zip(files,"AC"):
        rows=[json.loads(s) for s in Path("docs/semantic-"+name+".jsonl").read_text().splitlines()]
        assert sorted(r["case"] for r in rows)==list(range(16))
        for r in rows:
            runs[r["case"],base]=r.get("draft")
            runs[r["case"],chr(ord(base)+1)]=r.get("question")
    return runs

def shuffled(runs):
    items=sorted(set((i,q) for (i,a),q in runs.items() if q))
    random.Random(8321).shuffle(items)
    return dict(enumerate(items,1))

def report(runs,items,scores):
    assert set(scores)==set(items) and all(v in (0,1,2) for v in scores.values())
    grades={items[k]:v for k,v in scores.items()}
    results={}
    for arm in "ABCD":
        values=[grades.get((i,runs[i,arm]),-1) for i in range(16)]
        results[arm]=values
        print(arm,"Useful, partial, unsupported, absent",*[values.count(k) for k in (2,1,0,-1)],
              "unseen useful",values[4:10].count(2),"control emissions",sum(v>=0 for v in values[10:]))
    for a,b in (("A","C"),("B","D"),("C","D")):
        pairs=list(zip(results[a],results[b]))
        win=sum(x!=2 and y==2 for x,y in pairs)
        loss=sum(x==2 and y!=2 for x,y in pairs)
        n=win+loss
        print(b,"vs",a,win,loss,"exact two-sided p",min(1,2*sum(comb(n,i) for i in range(min(win,loss)+1))/2**n))

if __name__=="__main__":
    holdout="--holdout" in sys.argv
    repeat="--repeat" in sys.argv
    runs=load(holdout,repeat)
    items=shuffled(runs)
    path=Path("docs/semantic-holdout-ratings.json" if holdout else "docs/semantic-ratings.json")
    if repeat:
        path=path.with_name(path.stem+"-repeat.json")
    if not path.exists():
        for k,(i,q) in items.items():
            print(k,i,q)
    else:
        report(runs,items,{int(k):v for k,v in json.loads(path.read_text(encoding="utf-8-sig")).items()})
