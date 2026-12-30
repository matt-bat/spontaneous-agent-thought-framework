"""Shared live drafts, with isolated budgets for each screening treatment."""
import json
import random
import tempfile
from pathlib import Path
from threading import Event
from worker import Budget, Limits, State, Halt
from conceptual import ConceptEvaluator, valid
import sys
if "--replicate" in sys.argv:
    from concept_replication import CASES
else:
    from concept_cases import CASES
from semantic import EvidenceEvaluator, target_specific
from local_model import negated

LOG=Path("docs/concept-replication.jsonl" if "--replicate" in sys.argv else "docs/concept-live.jsonl")


def run():
    limits=Limits(tokens=8192,daily=8192*len(CASES),calls=4,cycles=1,seconds=90)
    with tempfile.TemporaryDirectory() as tmp, LOG.open("a",encoding="utf8") as out:
        seen={json.loads(line)["id"] for line in LOG.read_text(encoding="utf8").splitlines()}
        state=State(Path(tmp)/"trial.db")
        for i in random.Random(932).sample(range(len(CASES)),len(CASES)):
            if i in seen:
                continue
            a,b,*prior=CASES[i]
            owner=state.claim(limits,False)
            budget=Budget(state,owner,limits,Event())
            row=dict(id=i,accepted=[],question="",metric="")
            try:
                model=ConceptEvaluator(budget,prior,sources=(a,b))
                if not negated(a) and not negated(b):
                    proposal=model.propose(a,b)
                    row.update(proposal)
                    q=proposal["question"]
                    if valid(proposal) and target_specific(q,a,b):
                        if model.novel(q):
                            row["accepted"].append("A")
                        row["similarity"]=model.similarity
                        evidence=EvidenceEvaluator(budget,prior,sources=(a,b))
                        if evidence.transfer_novel(q,a,b):
                            row["accepted"].append("B")
                        if model.accept(q,a,b):
                            row["accepted"].append("C")
                        row["mechanism"]=model.concept
            except (ValueError,Halt,RuntimeError,OSError) as exc:
                row["error"]=type(exc).__name__
            finally:
                with state.write() as db:
                    db.execute("UPDATE worker SET owner='',expires=0 WHERE owner=?",(owner,))
            row.update(calls=budget.calls,tokens=budget.reported)
            out.write(json.dumps(row)+"\n")
            out.flush()


if __name__=="__main__":
    run()
