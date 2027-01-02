"""Create an arm-masked worksheet, then validate and summarize the completed trial."""
import csv
import json
from collections import Counter
from pathlib import Path
import sys
from longitudinal_review import FIELDS,sample
from exploration import transfer_error,direction_error


def check(rows):
    if len(rows)!=900:
        raise ValueError("expected 900 scheduled opportunities")
    for i in range(0,len(rows),6):
        block=rows[i:i+6]
        assert [r["arm"] for r in block]==list("ABCDEF")
        assert len({(r["origin"],r["day"]) for r in block})==1
        assert all(r["day"]==i//90+1 for r in block)
    for r in rows:
        assert r["calls"]<=24 and r["reserved"]<=96000
        if r["arm"] in "DEF" and r["draft"] is not None:
            error=transfer_error(*r["pair"],r["draft"])
            if error and r["reason"]!=error:
                raise ValueError((sample(r),error,r["reason"]))


def summarize(rows,grades):
    print("Fresh generations",sum(r["live"] for r in rows))
    for arm in "ABCDEF":
        group=[r for r in rows if r["arm"]==arm]
        assert len(set((r["day"],r["origin"]) for r in group))==150
        used=set()
        delivered=set()
        strong=set()
        days=Counter()
        counts=Counter()
        for r in group:
            pair=tuple(r["pair"])
            used.add(pair)
            if r["decision"]:
                assert r["decision"]["candidate"]==r["draft"]
                delivered.add(pair)
                grade=grades[sample(r)[0]]
                counts[grade]+=1
                if grade==2 and pair not in strong:
                    strong.add(pair)
                    days[r["day"]]+=1
        print(arm,"coverage",len(used),"inbox",sum(counts.values()),"strong partial weak",
              *[counts[k] for k in (2,1,0)],"new strong",len(strong),"repeat pairs",sum(counts.values())-len(delivered),
              "tokens",sum(r["reported"] for r in group),"non-neutral",
              sum(r["scores"].get("confidence",.5)!=.5 for r in group))
        print("daily",*[days[d] for d in range(1,11)])
        print("ratings",Counter(r.get("rating") for r in group if r["decision"]))
    rejected=[r for r in rows if r["arm"]=="F" and r["decision"] and direction_error(r["pair"][0],r["draft"])]
    print("Post hoc removals by grade",Counter(grades[sample(r)[0]] for r in rejected))
    for a,b in ("CD","DE","DF","EF"):
        one,two=([r for r in rows if r["arm"]==arm] for arm in (a,b))
        same=[(x,y) for x,y in zip(one,two) if x["pair"]==y["pair"]]
        print(a,b,"matched",len(same),"changed rules",sum(x["rule"]!=y["rule"] for x,y in same),
              "changed inbox",sum(x["decision"]!=y["decision"] for x,y in same))


if __name__=="__main__":
    folder=Path(sys.argv[1] if len(sys.argv)>1 else "docs")
    free="--free" in sys.argv[2:]
    name="free" if free else "explorer"
    rows=list(map(json.loads,(folder/(name+".jsonl")).read_text(encoding="utf8").splitlines()))
    if free:
        assert len(rows)==96
        workers=("CachedMemory","Explorer","ContextExplorer")
        assert [(r["slot"],r["arm"]) for r in rows]==[(i,w) for i in range(32) for w in workers]
        print("Fresh calls",sum(r["live"] for r in rows))
        rows=[r for r in rows if "pair" in r]
    else:
        check(rows)
    examples={tuple(sample(r)) for r in rows}
    assert len({x[0] for x in examples})==len(examples)
    sheet=folder/(name+"-review.csv")
    if not sheet.exists():
        with sheet.open("x",newline="",encoding="utf8") as f:
            writer=csv.writer(f)
            writer.writerow(FIELDS)
            for x in sorted(examples):
                writer.writerow([*x,"",""])
    else:
        with sheet.open(encoding="utf-8-sig",newline="") as f:
            graded=list(csv.DictReader(f))
        assert len(graded)==len(examples)
        assert {tuple(r[k] for k in FIELDS[:4]) for r in graded}==examples
        assert all(r["grade"] in ("0","1","2") and r["reason"] for r in graded)
        grades={r["id"]:int(r["grade"]) for r in graded}
        if free:
            for worker in workers:
                cohort=[r for r in rows if r["arm"]==worker]
                print(worker,len(cohort),"routed",len({tuple(r["pair"]) for r in cohort}),
                      "pairs",Counter(grades[sample(r)[0]] for r in cohort if r["decision"]))
        else:
            summarize(rows,grades)
