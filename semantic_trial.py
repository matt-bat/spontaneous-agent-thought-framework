"""Matched synthetic transfer evaluation, one directed pair per attempt."""
import json
import random
import sys
import tempfile
import time
from pathlib import Path
from threading import Event
from worker import Budget, Limits, State, Halt
from cognition import Fact, Request
from refinement import RelationshipEvaluator

PAIRS = [
("Theaters stagger entry times to reduce crowding.","Ferry passengers board together causing crowding at gates."),
("Factories batch orders to reduce setup time.","Clinics waste setup time processing individual samples."),
("Hospitals reserve beds for unexpected patients.","Hotels turn away unexpected guests when rooms fill up."),
("Farmers rotate grazing areas to distribute wear.","Couriers report uneven wear across delivery vans."),
("Engineers test a small prototype before mass production to catch defects early.","Publishers print entire editions before discovering layout errors."),
("Pilots use a checklist before takeoff to prevent omissions.","Caterers often forget items when packing orders."),
("Shops group products by popularity to shorten search time.","Archivists spend excessive time finding frequently requested records."),
("Train operators separate express and local traffic to reduce delays.","Short tasks wait behind long tasks in a shared computing queue."),
("Factories reclaim waste heat to reduce energy use.","Bakeries vent hot air while paying to heat water."),
("Shops reorder stock when inventory falls below a threshold to prevent shortages.","Pharmacies run out of supplies between scheduled deliveries."),
("Ferry passengers board together causing crowding at gates.","Theaters stagger entry times to reduce crowding."),
("Caterers often forget items when packing orders.","Pilots use a checklist before takeoff to prevent omissions."),
("Hospitals reserve beds for unexpected patients.","Gardeners photograph flower beds in spring."),
("Banks isolate failed services to prevent outages.","Artists paint the banks of rivers."),
("Farmers rotate fields to restore soil fertility.","Astronomers observe planets that rotate on their axes."),
("Clinics batch tests to reduce setup costs.","Bakeries must not batch orders because allergens could mix.")]
def run(arm):
    from semantic_holdout import HOLDOUT, FINAL
    cases=HOLDOUT if arm in ("R","E","F") else PAIRS
    if arm in ("J","K","L","M"):
        cases=FINAL
    if arm in ("A","R","J"):
        factory=RelationshipEvaluator
    elif arm=="L":
        from semantic import AnalogyEvaluator, eligible
        from cognition import Decision
        class Replay(AnalogyEvaluator):
            def consider(self,req):
                if not eligible(*(f.text for f in req.facts)):
                    self.reason="missing_direction"
                    return Decision("No problem.",tuple(f.id for f in req.facts))
                return super().consider(req)

            def novel(self,q):
                # Record source similarity for diagnostic review on this synthetic corpus.
                self.passed=super().novel(q)
                return self.match is None or self.match=="semantic"
        factory=Replay
    elif arm=="M":
        from semantic import EvidenceEvaluator as factory
    elif arm=="K":
        from semantic import HybridEvaluator as factory
    elif arm=="C":
        from semantic import SemanticEvaluator
        factory=SemanticEvaluator
    elif arm in ("F","G"):
        from semantic import AnalogyEvaluator as factory
    elif arm=="E":
        from semantic import TransferTest as factory
    else:
        raise ValueError(arm)
    path=Path("docs/semantic-"+arm+".jsonl")
    limits=Limits(tokens=8192,daily=8192*len(cases),calls=4,cycles=1,seconds=90)
    with tempfile.TemporaryDirectory() as tmp, path.open("a",encoding="utf8") as out:
        state=State(Path(tmp)/"trial.db")
        seen={json.loads(s)["case"] for s in path.read_text(encoding="utf8").splitlines()}
        for i in random.Random(571).sample(range(len(cases)),len(cases)):
            if i in seen:
                continue
            owner=state.claim(limits,False)
            budget=Budget(state,owner,limits,Event())
            model=factory(budget,[],sources=cases[i])
            req=Request(tuple(Fact(k,t) for k,t in zip(("source","target"),cases[i])),())
            start=time.monotonic()
            row=dict(case=i)
            try:
                d=model.consider(req)
                row["question"]=d.candidate
                if arm in ("A","R","J"):
                    row["draft"]=model.arms["A"]
                if not d.candidate:
                    row["reason"]=model.reason
            except (ValueError,Halt,RuntimeError,OSError) as e:
                row["error"]=type(e).__name__
            finally:
                with state.write() as db:
                    db.execute("UPDATE worker SET owner='',expires=0 WHERE owner=?",(owner,))
            if arm in ("C","E","F","G"):
                row["draft"]=model.draft
            if arm=="L":
                row.update(similarity=model.similarity,pass_original=getattr(model,"passed",False),draft=model.draft)
            row.update(calls=budget.calls,tokens=budget.reported,seconds=round(time.monotonic()-start,3))
            out.write(json.dumps(row)+"\n")
            out.flush()

if __name__=="__main__":
    run(sys.argv[1])
