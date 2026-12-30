"""Final paired comparison. Write the anonymous panel before reading arm scores."""
from pathlib import Path
from semantic_review import shuffled
from semantic_holdout import FINAL
import json
import csv
from math import comb


def panel():
    arms={}
    for run in "JK":
        rows=[json.loads(s) for s in Path("docs/semantic-"+run+".jsonl").read_text().splitlines()]
        assert sorted(r["case"] for r in rows)==list(range(len(FINAL)))
        for r in rows:
            i=r["case"]
            if run=="J":
                arms[i,"baseline"]=r.get("draft")
                arms[i,"rules"]=r.get("question")
            else:
                arms[i,"hybrid"]=r.get("question")
        print(run,"calls",sum(r["calls"] for r in rows),"tokens",sum(r["tokens"] for r in rows),
              "errors",sum("error" in r for r in rows))
    return arms


if __name__=="__main__":
    arms=panel()
    items=shuffled(arms)
    path=Path("docs/semantic-final-ratings.json")
    if not path.exists():
        with open("docs/semantic-blind.csv","w",encoding="utf8",newline="") as f:
            writer=csv.writer(f)
            writer.writerow(["id","source","target","question","score"])
            for k,(i,q) in items.items():
                print(k,i,q)
                writer.writerow([k,*FINAL[i],q,""])
    else:
        scores=json.loads(path.read_text(encoding="utf-8-sig"))
        assert set(scores)==set(map(str,items)) and all(g in [0,1,2] for g in scores.values())
        grades={items[int(k)]:v for k,v in scores.items()}
        results={}
        for name in ("baseline","rules","hybrid"):
            seq=[grades.get((i,arms[i,name]),-1) for i in range(len(FINAL))]
            results[name]=seq
            print(name,"useful, partial, unsupported, absent",*[seq.count(v) for v in (2,1,0,-1)],
                  "extended useful",seq[3:8].count(2),"control emissions",sum(v>=0 for v in seq[8:]))
        pairs=list(zip(results["rules"],results["hybrid"]))
        w=sum(a!=2 and b==2 for a,b in pairs)
        l=sum(a==2 and b!=2 for a,b in pairs)
        print("hybrid wins/losses",w,l,"two-sided p",
              min(1,2*sum(comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l)))
