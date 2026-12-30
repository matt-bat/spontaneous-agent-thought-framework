"""Export the masked sheet before inspecting any condition outcomes."""
import csv
import json
import random
from math import comb
from pathlib import Path
from concept_trial import LOG, CASES
REPEAT="replication" in LOG.name


def rows():
    data=sorted(map(json.loads,LOG.read_text(encoding="utf8").splitlines()),key=lambda r:r["id"])
    if [r["id"] for r in data]!=list(range(len(CASES))):
        raise ValueError("incomplete panel")
    random.Random(284).shuffle(data)
    return data


def main():
    data=rows()
    sheet=Path("docs/concept-review.csv")
    ratings=Path("docs/concept-ratings.json")
    items={str(k):r for k,r in enumerate((r for r in data if r["question"]),1)}
    if REPEAT:
        sheet=Path("docs/concept-replication.csv")
        ratings=Path("docs/concept-replication-ratings.json")
    if not ratings.exists():
        with sheet.open("w",encoding="utf-8",newline="") as out:
            writer=csv.writer(out)
            writer.writerow(("key","source","target","prior","question","score"))
            for k,r in items.items():
                source,target,*prior=CASES[r["id"]]
                writer.writerow((k,source,target," ".join(prior),r["question"],""))
                print(k,r["id"],r["question"])
        return
    grades=json.loads(ratings.read_text(encoding="utf-8-sig"))
    if grades.keys()!=items.keys() or any(type(v)!=int or v not in (0,1,2) for v in grades.values()):
        raise ValueError("incomplete review")
    marks={r["id"]:grades[k] for k,r in items.items()}
    print("calls, tokens, errors",sum(r["calls"] for r in data),sum(r["tokens"] for r in data),sum("error" in r for r in data))
    useful={}
    for arm in "ABC":
        selected=[r["id"] for r in data if arm in r["accepted"]]
        useful[arm]={i for i in selected if marks[i]==2}
        print(arm,"useful partial unsupported absent controls",*[sum(marks[i]==v for i in selected) for v in (2,1,0)],
              len(data)-len(selected),sum(i>=(12 if REPEAT else 16) for i in selected),sorted(selected))
    for arm in "AB":
        wins=len(useful["C"]-useful[arm])
        losses=len(useful[arm]-useful["C"])
        n=wins+losses
        print("C vs",arm,wins,losses,min(1,2*sum(comb(n,k) for k in range(min(wins,losses)+1))/2**n))


if __name__=="__main__":
    main()
