"""Paired, unfocused Ollama trial on new transfer contexts."""
import json
import tempfile
from pathlib import Path
import sys
from autonomy import AutonomousExplorer,OriginPolicy
from exploration import ContextExplorer,GuardedExplorer
from causal_training import seed
from thought_layer import Web,Link,Node
from worker import State,Limits,local_post,run_once

PANEL="""Printers reuse spare card to reduce waste.|Shipwrights discard timber ends|Hat makers throw away felt scraps|Frame shops waste backing sheets|Weavers discard thread ends
Glass artists reclaim leftover shards to reduce waste.|Toy makers waste plastic cutoffs|Publishers discard proof sheets|Floor installers throw away tile fragments|Sailmakers discard canvas ends
Cabinetmakers repurpose leftover boards to prevent waste.|Jewelers waste brass wire|Basket makers discard reeds|Milliners throw away lace remnants|Leatherworkers discard strap ends
Audition panels mask applicant names to reduce favoritism.|Scholarship panels show bias toward wealthy schools|Contest officials favor popular poets|Festival judges favor established bands|Selectors overlook unknown dancers
Review boards hide author names to reduce bias.|Reviewers show bias toward senior scientists|Editors favor celebrity contributors|Art jurors favor famous studios|Readers overlook new columnists
Recruiters conceal candidate identities to limit favoritism.|Coaches favor returning players|Prize committees show bias toward large teams|Producers overlook unsigned musicians|Judges favor hometown choirs
Librarians send reminders before returns to reduce overdue loans.|Tutors forget parent calls|Voters overlook registration deadlines|Clubs forget venue bookings|Exhibitors miss shipping deadlines
Inspectors independently verify each count to catch errors.|Clerks overlook postage errors|Vendors report inaccurate receipts|Referees miss tally errors|Couriers overlook routing mistakes
Commuters register online before departure to avoid queues.|Museum ticket desks are crowded|Stadium entry queues are too long|Campsite check-in lines are too long|Sports center counters are crowded
Vendors sell subscriptions to stabilize monthly income.|Publishers face unpredictable income|Craft sellers struggle with inconsistent sales|Community stations face uncertain donations|Photographers face unpredictable revenue
Designers adjust table height to reduce discomfort.|Dentists report neck discomfort at counters|Technicians struggle with high desks|Calligraphers report back pain at benches|Drafters struggle with low tables
Painters keep pigments nearby to shorten walking distances.|Cleaners walk too far for supplies|Sailors struggle to reach ropes|Cashiers lose time fetching bags|Coaches walk too far for cones
Clerks use a checklist to reduce omissions.|The clock has two hands|A folder is green|The store opens on Tuesdays|The lobby has a fountain"""


class Origins(OriginPolicy,ContextExplorer):
    pass


class Checked(OriginPolicy,GuardedExplorer):
    pass


ARMS=(ContextExplorer,Origins,Checked,AutonomousExplorer)


def scene(history):
    nodes=list(history.nodes.values())
    links=[]
    for i,line in enumerate(PANEL.splitlines()):
        for j,text in enumerate(line.split("|")):
            k=f"g{i}-{j}"
            nodes.append(Node(k,k,None,(0,0,0),text=text))
            if j:
                links.append(Link(f"g{i}-0",k,k))
    return Web(nodes,links)


def main(folder):
    folder.mkdir(exist_ok=True,parents=True)
    memo={}
    with tempfile.TemporaryDirectory() as tmp,(folder/"origins.jsonl").open("x",encoding="utf8") as out:
        now=1800000000
        for day in range(20):
            states=[State(Path(tmp)/str(a),clock=lambda:now) for a in range(4)]
            if not day:
                for state in states:
                    web=scene(seed(state))
            for n in range(16):
                slot=day*16+n
                now=1800000000+day*86400+4500*(n+1)
                for a,cls in enumerate(ARMS):
                    row=dict(arm="ABCD"[a],day=day+1,slot=slot,live=0)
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
                            row.update(rule=self.used_run,draft=self.draft)
                            return result
                    result=run_once(web,lambda p:True,states[a],seed=45071+slot,post=post,
                        evaluator_factory=Probe,scheduled=True,wave_mode="controlled",
                        limits=Limits(cycles=1,calls=24,tokens=90000,daily=1600000))
                    result.pop("id")
                    out.write(json.dumps(dict(row,**result))+"\n")
                    out.flush()
            print(day+1,flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1] if len(sys.argv)>1 else "docs"))
