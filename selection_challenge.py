"""Frozen day-eight feedback on mixed-cue transfers, independent per case."""
import json
import sys
import tempfile
from pathlib import Path
from adaptive_memory import CachedMemory, WeightedMemory
from longitudinal import scene, seed, Node, Link, Web, State, Limits, local_post, run_once
from worker import fingerprint

CASES="""Judges independently check anonymous scores to avoid favoritism.|Contest judges favor local performers
Auditors hide identities and independently verify each invoice.|Expense reviewers miss frequent arithmetic errors
Staff independently verify online registrations before arrival.|Convention entry queues are too long
Schools send reminders for online registration before arrival.|Families forget permission deadlines
Editors have another reader review unnamed manuscripts.|Essay judges show bias toward known authors
Clerks send reminders to double-check each entry.|Volunteers make frequent transcription mistakes
Inspectors check recurring subscription payments for errors.|Patrons struggle with incorrect charges
Teams independently review anonymous comments.|Award committees show bias toward senior nominees
A second clerk verifies web bookings before check-in.|Passengers face crowded ticket counters
Teachers remind pupils to independently verify answers.|Trainees forget to submit practice sheets
Two staff compare entries without seeing the authors.|Reviewers overlook inventory errors
Libraries send automatic alerts before subscriptions expire.|Members forget renewal dates"""


def main(folder):
    history=[r for r in map(json.loads,(folder/"longitudinal.jsonl").read_text(encoding="utf8").splitlines())
             if r["arm"]=="C"]
    assert len(history)==96
    allow=lambda path:True
    with (folder/"challenge.jsonl").open("x",encoding="utf8") as log:
        for index,line in enumerate(CASES.splitlines()):
            pair=line.split("|")
            memo={}
            for cls in (CachedMemory,WeightedMemory):
                with tempfile.TemporaryDirectory() as tmp:
                    start=1800000000
                    state=State(Path(tmp)/"db",clock=lambda:start)
                    old,_=scene(seed(state))
                    web=Web([*old.nodes.values(),*[Node(k,k,None,(0,0,0),text=t)
                            for k,t in zip("xy",pair)]],[Link("x","y","test")])
                    with state.write() as db:
                        for n,r in enumerate(history):
                            if not r["decision"]:
                                continue
                            ids=r["decision"]["evidence"]
                            created=start+n//12*86400+(n%12+1)*4000
                            db.execute("INSERT INTO inbox VALUES(?,?,?,?)",
                                       (str(n),"test",created,json.dumps(r["decision"])))
                            db.execute("INSERT INTO feedback VALUES(?,?,?)",
                                       (str(n),fingerprint(web,ids),r["rating"]))
                            if r["rule"]:
                                db.execute("INSERT INTO mechanism_use VALUES(?,?)",(str(n),r["rule"]))
                    state.clock=lambda:start+8*86400
                    row=dict(pair=pair,arm=cls.__name__,index=index,live=0)
                    def post(route,body,timeout):
                        key=json.dumps([route,body],sort_keys=True)
                        if key not in memo:
                            row["live"]+=int(route=="generate")
                            memo[key]=local_post(route,body,timeout)
                        return memo[key]
                    class Probe(cls):
                        def consider(self,request):
                            answer=super().consider(request)
                            row.update(rule=self.used_run,draft=self.draft,scores=getattr(self,"scores",{}))
                            return answer
                    result=run_once(web,allow,state,limits=Limits(tokens=80000,daily=100000,calls=24,cycles=1),
                                    seed=index,focus="x",post=post,evaluator_factory=Probe,wave_mode="controlled")
                    result.pop("id")
                    log.write(json.dumps(dict(row,**result))+"\n")
                    log.flush()


if __name__=="__main__":
    main(Path(sys.argv[1] if len(sys.argv)>1 else "docs"))
