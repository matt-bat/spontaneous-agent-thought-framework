"""Matched baseline and discovery generations with shared ablations."""
import json
import random
import sys
import tempfile
from pathlib import Path
from threading import Event
from worker import Budget, Limits, State, Halt
from cognition import Fact, Request
from conceptual import ConceptEvaluator, valid, mechanisms
from semantic import target_specific
from local_model import negated
if "--repeat" in sys.argv:
    from discovery_repeat import CASES
else:
    from discovery_cases import CASES
PREFIX="replication-" if "--repeat" in sys.argv else ""


def run(mode):
    assert not any(mechanisms(a) for a,b,*_ in CASES)
    assert mode in ("baseline","discover")
    limits=Limits(tokens=8192,daily=8192*len(CASES),calls=4,cycles=1,seconds=90)
    log=Path("docs/discovery-"+PREFIX+mode+".jsonl")
    with tempfile.TemporaryDirectory() as tmp, log.open("a",encoding="utf8") as out:
        seen={json.loads(s)["id"] for s in log.read_text(encoding="utf8").splitlines()}
        state=State(Path(tmp)/"trial.db")
        for i in random.Random(491).sample(range(len(CASES)),len(CASES)):
            if i in seen:
                continue
            a,b,*past=CASES[i]
            owner=state.claim(limits,False)
            budget=Budget(state,owner,limits,Event())
            row=dict(id=i,accepted=[],question="")
            try:
                if mode=="baseline":
                    model=ConceptEvaluator(budget,past,sources=[a,b])
                    if not negated(a) and not negated(b):
                        proposal=model.propose(a,b)
                        row.update(proposal)
                        q=proposal["question"]
                        if valid(proposal) and target_specific(q,a,b):
                            if model.novel(q):
                                row["accepted"].append("A")
                            if model.accept(q,a,b):
                                row["accepted"].append("B")
                else:
                    from discovery import DiscoveryEvaluator
                    model=DiscoveryEvaluator(budget,past,sources=[a,b])
                    result=model.consider(Request((Fact("a",a),Fact("b",b)),()))
                    row.update(model.proposal)
                    if model.draft:
                        row["accepted"].append("C")
                    if result.candidate:
                        row["accepted"].append("D")
                    else:
                        row["reason"]=model.reason
            except (ValueError,Halt,RuntimeError,OSError) as exc:
                row["error"]=type(exc).__name__
            finally:
                with state.write() as db:
                    db.execute("UPDATE worker SET owner='',expires=0 WHERE owner=?",(owner,))
            row.update(calls=budget.calls,tokens=budget.reported)
            out.write(json.dumps(row)+"\n")
            out.flush()


if __name__=="__main__":
    run(sys.argv[1])
