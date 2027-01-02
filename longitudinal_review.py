"""Build a method-masked review sheet or summarize a completed trial."""
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

FIELDS=["id","source","target","question","grade","reason"]


def sample(row):
    data=[*row["pair"],row["draft"] or ""]
    return [hashlib.sha256(json.dumps(data).encode()).hexdigest()[:8],*data]


def report(rows,ratings,extra,challenge):
    assert len(rows)==288
    for i in range(0,len(rows),3):
        group=rows[i:i+3]
        assert [r["arm"] for r in group]==list("ABC")
        assert len({(r["day"],r["origin"]) for r in group})==1
    assert len(extra)==96 and len(challenge)==24
    assert [(r["day"],r["origin"]) for r in extra]==[(r["day"],r["origin"]) for r in rows[::3]]
    for arm in "ABCD":
        group=[r for r in rows+extra if r["arm"]==arm]
        assert len(set((r["day"],r["origin"]) for r in group))==96
        seen=set()
        for r in group:
            r["grade"]=ratings[sample(r)[0]]
            r["new"]=False
            if r["grade"]==2 and r["decision"]:
                key=tuple(r["pair"])
                r["new"]=key not in seen
                seen.add(key)
        print(arm,"day attempts accepted strong partial weak uniqueStrong strongWithheld")
        for day in [*range(1,9),0]:
            block=[r for r in group if not day or r["day"]==day]
            counts=Counter(r["grade"] for r in block if r["decision"])
            print(day,len(block),sum(counts.values()),counts[2],counts[1],counts[0],
                  sum(r["new"] for r in block),sum(r["grade"]==2 and not r["decision"] for r in block))
        print("live inputs reported reserved hits misses",*[sum(r.get(k,r["scores"].get(k,0)) for r in group)
              for k in ("live","inputs","reported","reserved","hits","misses")])
        print("coverage",len(set(tuple(r["pair"]) for r in group)),
              "nonneutral",sum(r["scores"].get("confidence",.5)!=.5 for r in group),
              "rules",sum(bool(r["rule"]) for r in group),
              "strong without rule",sum(r["new"] and not r["rule"] for r in group),
              Counter(r.get("rating") for r in group),Counter(r["reason"] for r in group))
    for arm in ("CachedMemory","WeightedMemory"):
        part=[r for r in challenge if r["arm"]==arm]
        print(arm, "drafts",Counter(ratings[sample(r)[0]] for r in part),
              "inbox",Counter(ratings[sample(r)[0]] for r in part if r["decision"]))
    print("challenge switches",[a["index"] for a,b in zip(challenge[::2],challenge[1::2])
                                if a["rule"]!=b["rule"]])
    for j in [1,2]:
        print("A vs","ABC"[j],{k:sum(a[k]!=b[k] for a,b in zip(rows[::3],rows[j::3]))
                               for k in ["pair","rule","draft","decision","reason"]})


if __name__=="__main__":
    folder=Path(sys.argv[1] if len(sys.argv)>1 else "docs")
    rows=list(map(json.loads,(folder/"longitudinal.jsonl").read_text(encoding="utf8").splitlines()))
    def load(name):
        return list(map(json.loads,(folder/name).read_text(encoding="utf8").splitlines()))
    extra=load("exploration.jsonl")
    challenge=load("challenge.jsonl")
    examples={tuple(sample(r)) for r in rows+extra+challenge}
    assert len({x[0] for x in examples})==len(examples)
    sheet=folder/"longitudinal-review.csv"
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
        report(rows,{r["id"]:int(r["grade"]) for r in graded},extra,challenge)
