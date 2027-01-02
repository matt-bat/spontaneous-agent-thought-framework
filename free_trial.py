"""No-focus smoke trial. Let the worker choose both ends of an association."""
import json
from pathlib import Path
import sys
import tempfile
from explorer_trial import (Web,Node,Link,seed,State,Limits,local_post,run_once,
                            CachedMemory,Explorer,ContextExplorer)

PANEL=[
    ("Bands send reminders before concerts to reduce missed bookings.",
     "Diners forget reservations","Players overlook tournament deadlines"),
    ("Record keepers ask another person to independently verify totals to catch errors.",
     "Clerks report frequent invoice errors","Coaches overlook scorekeeping mistakes"),
    ("Publishers conceal author names to reduce bias.",
     "Judges favor veteran filmmakers","Recruiters show bias toward familiar schools"),
    ("Travelers register online before arrival to avoid queues.",
     "Marathon check-in lines are too long","Library enrollment desks are crowded"),
    ("Chefs keep tools nearby to shorten walking distances.",
     "Painters walk too far to fetch rollers","Porters struggle to reach carts"),
    ("Artists reuse leftover paper to reduce waste.",
     "Upholsterers throw away fabric pieces","Carvers discard wood fragments")]


def main(folder):
    with tempfile.TemporaryDirectory() as tmp,(folder/"free.jsonl").open("x",encoding="utf8") as out:
        now=1800000000
        states=[State(Path(tmp)/str(i),clock=lambda:now) for i in range(3)]
        for state in states:
            history=seed(state)
        nodes=list(history.nodes.values())
        links=[]
        for i,row in enumerate(PANEL):
            for j,text in enumerate(row):
                k=f"n{i}-{j}"
                nodes.append(Node(k,k,None,(0,0,0),text=text))
                if j:
                    links.append(Link(f"n{i}-0",k,k))
        web=Web(nodes,links)
        memo={}
        for slot in range(32):
            now+=5500
            for state,cls in zip(states,(CachedMemory,Explorer,ContextExplorer)):
                row=dict(arm=cls.__name__,slot=slot,live=0)
                def post(route,body,timeout):
                    key=json.dumps([route,body],sort_keys=True)
                    if key not in memo:
                        row["live"]+=int(route=="generate")
                        memo[key]=local_post(route,body,timeout)
                    return memo[key]
                class Probe(cls):
                    def consider(self,request):
                        row["pair"]=[f.text for f in request.facts]
                        result=super().consider(request)
                        row["draft"]=self.draft
                        return result
                result=run_once(web,lambda p:True,state,post=post,seed=9300+slot,
                    scheduled=True,wave_mode="controlled",evaluator_factory=Probe,
                    limits=Limits(cycles=1,calls=20,tokens=65536,daily=1600000))
                result.pop("id")
                out.write(json.dumps(dict(row,**result))+"\n")
                out.flush()


if __name__=="__main__":
    main(Path(sys.argv[1] if len(sys.argv)>1 else "docs"))
