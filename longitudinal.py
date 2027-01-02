"""Paired synthetic scheduling trial. One private database per arm."""
import json
import random
import re
import tempfile
import sys
from pathlib import Path
from adaptive_memory import CachedMemory, WeightedMemory
from semantic_memory import RoleMemory
from thought_layer import Node, Link, Web
from causal_training import seed
from worker import State, Limits, run_once, local_post

# Each line is an origin, a simulated feedback cue, and four competing destinations.
PANEL="""Editors mask author names to limit favoritism.|mask|anonym|hide|conceal|remov;Poetry jurors favor famous writers;Pitch judges show bias toward alumni;Hiring panels overlook unfamiliar applicants;Grant reviewers struggle with prestige bias
Cashiers independently verify totals to catch errors.|verif|check|independent|second;Museum labels contain frequent errors;Payroll clerks miss overtime mistakes;Event rosters contain duplicate entries;Bookkeepers struggle with inaccurate refunds
Cooks keep popular utensils nearby to save steps.|close|near|reach|plac;Gardeners walk too far for gloves;Stagehands lose time fetching cables;Librarians walk too far for stamps;Potters struggle to reach sponges
Tailors reuse leftover cloth for patches to reduce waste.|reus|repurpos|leftover|scrap;Carpenters discard wood offcuts;Florists throw away short stems;Printers discard unused paper strips;Mosaic artists waste broken tiles
Tutors send reminders before lessons to reduce missed sessions.|remind|alert|notif;Volunteers forget scheduled shifts;Members forget equipment returns;Tenants miss inspection appointments;Choirs struggle with missed rehearsals
Runners register online before races to avoid waiting.|online|advance|preregist|digital;Festival entry queues are too long;Workshop registration desks are crowded;Ferry passengers face long ticket lines;Gallery openings have slow admission
Adjustable music stands reduce neck discomfort for performers.|height|adjust|rais;Sculptors report back discomfort at benches;Lecturers struggle with low podiums;Children struggle with high easels;Baristas report discomfort at fixed counters
Roasters sell monthly subscriptions to stabilize income.|recurr|subscr|monthly;Theater income is unpredictable;Farmers struggle with uncertain sales;Illustrators face inconsistent revenue;Radio donations are unpredictable
Contest staff privately double-check unsigned ballots for errors.|verif|check|independent;Race officials miss timing errors;Auction records contain costly mistakes;School vote totals are inconsistent;Clubs struggle with inaccurate counts
Coaches send digital prompts before online enrollment closes.|remind|alert|notif|prompt;Students forget application deadlines;Singers miss audition deadlines;Teams overlook renewal dates;Parents forget camp enrollment dates
A workshop keeps spare scraps close for reuse.|reus|repurpos|leftover;Framers discard spare mat board;Jewellers discard silver trimmings;Quilters throw away fabric ends;Bookbinders waste leather fragments
Trams display route colors on doors.|impossible;The market opens on Fridays;The park has three fountains;Bakers use blue aprons;The studio faces east"""


def scene(history):
    nodes=list(history.nodes.values())
    links=[]
    cues={}
    for i,line in enumerate(PANEL.splitlines()):
        header,*targets=line.split(";")
        source,cue=header.split("|",1)
        k=f"s{i}"
        cues[k]=cue
        nodes.append(Node(k,k,None,(0,0,0),text=source))
        for j,t in enumerate(targets):
            dest=f"t{i}-{j}"
            nodes.append(Node(dest,dest,None,(0,0,0),text=t))
            links.append(Link(k,dest,dest))
    return Web(nodes,links),cues


def main(explore=False):
    rng=random.Random(502)
    memo={}
    allow=lambda p:True
    limits=Limits(tokens=65536,daily=1000000,calls=20,cycles=1)
    folder=Path(sys.argv[1] if len(sys.argv)>1 else "docs")
    folder.mkdir(parents=True,exist_ok=True)
    filename="exploration.jsonl" if explore else "longitudinal.jsonl"
    visited=set()
    with tempfile.TemporaryDirectory() as tmp, (folder/filename).open("x",encoding="utf8") as out:
        seen=[set() for _ in range(3)]
        for day in range(8):
            now=1800000000+day*86400
            states=[State(Path(tmp)/str(a),clock=lambda:now) for a in range(3)]
            if day==0:
                for state in states:
                    web,cues=scene(seed(state))
            if explore and day%4==0:
                visited.clear()
            for origin in rng.sample(list(cues),len(cues)):
                now+=4000
                trial=rng.randrange(2**32)
                for a,cls in enumerate((RoleMemory,CachedMemory,WeightedMemory)):
                    if explore and a!=2:
                        continue
                    active=web
                    if explore:
                        active=Web(list(web.nodes.values()),[Link(origin,k,k) for k in web.nodes
                                   if k.startswith("t"+origin[1:]+"-") and k not in visited])
                    row=dict(day=day+1,arm="D" if explore else "ABC"[a],origin=origin,live=0,inputs=0)
                    def post(route,body,timeout):
                        key=json.dumps([route,body],sort_keys=True)
                        if route=="embed":
                            row["inputs"]+=len(body["input"])
                        # Keep primary retrieval live. Reuse other identical requests.
                        if route=="embed" and "truncate" in body and body["input"][0]==web.nodes[origin].text:
                            return local_post(route,body,timeout)
                        if key not in memo:
                            row["live"]+=int(route=="generate")
                            memo[key]=local_post(route,body,timeout)
                        return memo[key]
                    class Probe(cls):
                        def consider(self,request):
                            row["pair"]=[f.text for f in request.facts]
                            answer=super().consider(request)
                            row.update(rule=self.used_run,draft=self.draft,scores=getattr(self,"scores",{}))
                            return answer
                    result=run_once(active,allow,states[a],limits=limits,scheduled=True,
                                    focus=origin,seed=trial,post=post,evaluator_factory=Probe,wave_mode="controlled")
                    if explore:
                        visited.add(next(k for k,v in web.nodes.items() if v.text==row["pair"][1]))
                    run=result.pop("id")
                    if run:
                        q=result["decision"]["candidate"].lower()
                        pair=tuple(row["pair"])
                        rating="duplicate" if pair in seen[a] else (
                            "useful" if re.search(cues[origin],q) and
                            set(re.findall("[a-z]{5,}",pair[1].lower())) & set(re.findall("[a-z]{5,}",q))
                            else "dismissed")
                        states[a].rate(run,rating,web,allow)
                        seen[a].add(pair)
                        row["rating"]=rating
                    out.write(json.dumps(dict(row,**result))+"\n")
                    out.flush()
            print("finished day",day+1,flush=True)


if __name__=="__main__":
    main("--explore" in sys.argv[2:])
