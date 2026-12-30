"""Read paired trial outputs and independent of model acceptance, score usefulness."""
import json
from pathlib import Path
from quality_trial import CASES, FRESH, CHECK

def summary():
    from refinement import confidence
    losses=[]
    scores=json.loads(Path("docs/quality-ratings.json").read_text(encoding="utf-8-sig"))
    for name,cases in (("live",CASES),("fresh",FRESH),("check",CHECK),("structured",CHECK)):
        rows=[json.loads(s) for s in Path("docs/quality-"+name+".jsonl").read_text().splitlines()]
        assert sorted(r["case"] for r in rows)==list(range(len(cases)))
        print(name,len(cases),sum(r["calls"] for r in rows),sum(r["tokens"] for r in rows))
        if name!="structured":
            for r in rows:
                if r["arms"]["A"]:
                    y=scores[name][str(r["case"])+"A"]==2
                    losses.append(((confidence(r["arms"]["A"])-y)**2,(3/21-y)**2))
        for arm in "ABCD":
            grades=[]
            for r in rows:
                q=r["arms"][arm]
                if q:
                    key=str(r["case"])+("A" if q==r["arms"]["A"] else "D")
                    grades.append(scores[name][key])
            print(arm,len(grades),grades.count(2),grades.count(1),grades.count(0))
    print("Draft Brier scores, cue / constant", [sum(g)/len(g) for g in zip(*losses)])
if __name__=="__main__":
    summary()

