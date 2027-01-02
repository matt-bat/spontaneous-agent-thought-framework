"""Validate trial pairing, assemble de-identified worksheets and summarize."""
import csv
import json
from collections import Counter
from pathlib import Path
import sys
from exploration import direction_error
from longitudinal_review import FIELDS,sample


def check(rows):
    expected=[(s,s//16+1,a) for s in range(320) for a in "ABCD"]
    if [(r["slot"],r["day"],r["arm"]) for r in rows]!=expected:
        raise ValueError("incomplete or misaligned trial")
    for r in rows:
        assert r["calls"]<=24 and r["reserved"]<=90000
        if r["decision"]:
            assert r["decision"]["candidate"]==r["draft"]
        if r["arm"] in "CD" and r.get("draft"):
            reason=direction_error(r["pair"][0],r["draft"])
            if reason:
                assert r["reason"]==reason


def summary(rows,grades):
    print("fresh generations",sum(r["live"] for r in rows))
    for a in "ABCD":
        block=[r for r in rows if r["arm"]==a]
        routed=[r for r in block if r.get("pair")]
        inbox=[r for r in routed if r["decision"]]
        unique=set()
        strong=set()
        daily=Counter()
        for r in inbox:
            pair=tuple(r["pair"])
            unique.add(pair)
            if grades[sample(r)[0]]==2 and pair not in strong:
                daily[r["day"]]+=1
                strong.add(pair)
        print(a,"routed",len(routed),"pairs",len({tuple(r["pair"]) for r in routed}),
              "forward",sum(r["pair"][0].endswith(".") for r in routed),
              "inbox",len(inbox),"strong partial unsupported",
              *[sum(grades[sample(r)[0]]==g for r in inbox) for g in (2,1,0)],
              "first strong",len(strong),"repeat pair",len(inbox)-len(unique),
              "tokens",sum(r["reported"] for r in block))
        print("new strong by five-day block",*[sum(daily[d] for d in range(i,i+5)) for i in (1,6,11,16)])
        print("reasons",dict(Counter(r["reason"] for r in block)))
    for i in (1,2):
        paired=list(zip(rows[i::4],rows[i+1::4]))
        print("BC" if i==1 else "CD","same pair",sum(x.get("pair")==y.get("pair") for x,y in paired),
              "changed decision",sum(x["decision"]!=y["decision"] for x,y in paired))
    # Assess the new gate on fixed, older-validator deliveries independent of subsequent routing.
    baseline={tuple(sample(r)):r for r in rows if r["arm"]=="B" and r["decision"]}
    print("direction filter on unique B deliveries",
          Counter((grades[k[0]],bool(direction_error(k[1],k[3]))) for k in baseline))


def main(folder):
    rows=list(map(json.loads,(folder/"origins.jsonl").read_text(encoding="utf8").splitlines()))
    check(rows)
    examples={tuple(sample(r)) for r in rows if r.get("pair") and
              (r["decision"] or r["reason"] in ("masked_evaluator","reversed_resource_flow","prior_application"))}
    assert len({x[0] for x in examples})==len(examples)
    sheet=folder/"origins-review.csv"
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
        summary(rows,{r["id"]:int(r["grade"]) for r in graded})


if __name__=="__main__":
    main(Path(sys.argv[1] if len(sys.argv)>1 else "docs"))
