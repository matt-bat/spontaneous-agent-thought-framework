"""Live paired evaluation on held-out directed transfers."""
import json
import random
import sys
import tempfile
from pathlib import Path
from threading import Event
from worker import Budget, Limits, State, Halt
from cognition import Fact, Request
from discovery import DiscoveryEvaluator
if "--repeat" in sys.argv:
    from causal_replication import CASES
else:
    from causal_cases import CASES
PREFIX="repeat-" if "--repeat" in sys.argv else ""


def run(mode):
    if mode not in ("A","B","C","D","E"):
        raise ValueError(mode)
    limits=Limits(tokens=8192,daily=8192*len(CASES),calls=4,cycles=1,seconds=90)
    path=Path("docs/causal-"+PREFIX+mode+".jsonl")
    with tempfile.TemporaryDirectory() as tmp, path.open("a",encoding="utf8") as out:
        state=State(Path(tmp)/"trial.db")
        if mode in ("C","E"):
            from causal_training import seed
            graph=seed(state)
            state=State(state.path)
        seen={json.loads(line)["id"] for line in path.read_text(encoding="utf8").splitlines()}
        for i in random.Random(309).sample(range(len(CASES)),len(CASES)):
            if i in seen:
                continue
            a,b,*past=CASES[i]
            owner=state.claim(limits,False)
            budget=Budget(state,owner,limits,Event())
            row=dict(id=i,question="",draft="",memory=None)
            try:
                if mode=="A":
                    model=DiscoveryEvaluator(budget,past,sources=[a,b])
                else:
                    from causal import CausalEvaluator
                    model=CausalEvaluator(budget,past,sources=[a,b])
                    model.original_screen=not PREFIX
                    model.pilot=mode in ("B","C")
                    if mode in ("C","E"):
                        model.bind_store(state,graph,lambda p:True)
                result=model.consider(Request((Fact("a",a),Fact("b",b)),()))
                row.update(question=result.candidate or "",draft=model.draft or "",
                           reason=None if result.candidate else model.reason,
                           memory=getattr(model,"used_run",None))
            except (ValueError,Halt,RuntimeError,OSError) as exc:
                row["error"]=type(exc).__name__
            finally:
                with state.write() as db:
                    db.execute("UPDATE worker SET owner='',expires=0 WHERE owner=?",(owner,))
            row.update(calls=budget.calls,tokens=budget.reported)
            out.write(json.dumps(row)+"\n")
            out.flush()


if __name__=="__main__":
    for mode in sys.argv[1:]:
        if mode!="--repeat":
            run(mode)
