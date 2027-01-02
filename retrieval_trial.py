"""Factorial comparison. One live Qwen draft per retrieval method per eligible case."""
import json
import random
import sys
import tempfile
from pathlib import Path
from threading import Event
from cognition import Request,Fact
from worker import Budget,State,Limits,Halt
from causal import LearningEvaluator
from causal_training import seed
if "--repeat" in sys.argv:
    from retrieval_repeat import CASES
    PREFIX="repeat-"
else:
    from retrieval_cases import CASES
    PREFIX=""


def run(arm):
    if arm not in "ABCDEF" or len(arm)!=1:
        raise ValueError("unknown arm")
    factory=LearningEvaluator
    if arm!="A":
        from semantic_memory import SemanticMemory,RescueOnly,MatchedMemory,RoleMemory
        factory={"B":SemanticMemory,"C":RescueOnly,"D":MatchedMemory,"E":RoleMemory,"F":RoleMemory}[arm]
    limits=Limits(tokens=16384,daily=16384*len(CASES),calls=8,cycles=1,seconds=90)
    path=Path("docs/retrieval-"+PREFIX+arm+".jsonl")
    saved={}
    if arm in "CDE":
        origin={"C":"A","D":"B","E":"B"}[arm]
        saved={r["id"]:r for r in map(json.loads,Path("docs/retrieval-"+PREFIX+origin+".jsonl").read_text().splitlines())}
    with tempfile.TemporaryDirectory() as tmp,path.open("a",encoding="utf8") as out:
        state=State(Path(tmp)/"trial.db")
        graph=seed(state)
        state=State(state.path)
        seen={json.loads(line)["id"] for line in path.read_text().splitlines()}
        for i in random.Random(7341).sample(range(len(CASES)),len(CASES)):
            if i in seen:
                continue
            a,b,_,*prior=CASES[i]
            owner=state.claim(limits,False)
            budget=Budget(state,owner,limits,Event())
            row=dict(id=i,draft={},question="")
            model=factory(budget,prior,sources=(a,b))
            model.bind_store(state,graph,lambda path:True)
            ask=model.ask
            def capture(*args):
                if saved:
                    assert saved[i]["memory"]==model.used_run
                    if not saved[i]["draft"]:
                        raise ValueError("no draft")
                    result=saved[i]["draft"]
                else:
                    result=ask(*args)
                row["draft"]=result.copy()
                return result
            model.ask=capture
            try:
                result=model.consider(Request((Fact("a",a),Fact("b",b)),()))
                row["question"]=result.candidate or ""
                row["reason"]=None if result.candidate else model.reason
            except (Halt,RuntimeError,ValueError,OSError) as exc:
                row["error"]=type(exc).__name__
            finally:
                with state.write() as db:
                    db.execute("UPDATE worker SET owner='',expires=0 WHERE owner=?",(owner,))
            row.update(memory=model.used_run,calls=budget.calls,tokens=budget.reported,
                       scores=getattr(model,"scores",{}))
            out.write(json.dumps(row)+"\n")
            out.flush()


if __name__=="__main__":
    for arm in sys.argv[1:]:
        if arm!="--repeat":
            run(arm)
