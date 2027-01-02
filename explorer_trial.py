"""Fresh multi-arm synthetic trial. See docs/Explorer.md."""
from longitudinal import PANEL,Node,Web,Link,seed,State,Limits,run_once,local_post,CachedMemory,WeightedMemory
from exploration import Explorer,ValidatedExplorer,GlobalExplorer,ContextExplorer
import json
import random
import re
import sys
import tempfile
from pathlib import Path

TARGETS="""Debate judges favor famous schools;Editors show bias toward staff writers;Talent scouts favor local dancers;Critics overlook unknown painters
Warehouse manifests contain frequent errors;Dispatchers overlook address mistakes;Cataloguers struggle with incorrect dates;Accountants miss billing errors
Mechanics walk too far for wrenches;Weavers struggle to reach bobbins;Stylists lose time fetching brushes;Ushers walk too far for programs
Bakers discard bread ends;Weavers throw away yarn remnants;Glaziers discard glass fragments;Costume makers waste ribbon scraps
Mentors forget coaching calls;Readers miss book return deadlines;Guides forget morning tours;Vendors overlook permit deadlines
Aquarium ticket queues are too long;Training check-in desks are crowded;Skiers face long rental lines;Visitors struggle with slow badge pickup
Cartoonists report neck discomfort at desks;Conductors struggle with low stands;Watchmakers report back discomfort at tables;Cashiers struggle with high screens
Dance studio income is unpredictable;Beekeepers face inconsistent sales;Podcasters struggle with uncertain revenue;Shelter donations are unpredictable
League officials miss scoring errors;Box offices overlook refund errors;Archivists struggle with inaccurate indexes;Auctioneers miss bidding mistakes
Applicants forget scholarship deadlines;Cyclists overlook race deadlines;Families miss recital signup dates;Delegates forget conference enrollment dates
Metalworkers discard copper scraps;Designers throw away paper samples;Ceramicists waste clay fragments;Cobblers discard leather offcuts
The station has four windows;Cooks wear white hats;A bell rings at noon;The theater faces north"""
MIXED="""Schools send reminders for online registration before arrival.|remind|online|alert;Teams forget roster deadlines;Exhibition entry queues are too long;Parents forget enrollment deadlines;Fair registration desks are crowded
Auditors hide identities and independently verify each invoice.|verif|check|mask|anonym;Judges show bias toward sponsors;Clerks overlook price errors;Panels favor famous candidates;Treasurers struggle with incorrect charges
A second clerk verifies web bookings before check-in.|online|verif|check;Airport counters are crowded;Travel agents miss booking errors;Hotel queues are too long;Tour operators overlook reservation mistakes"""
CASES=[a.split(";")[0]+";"+b for a,b in zip(PANEL.splitlines(),TARGETS.splitlines(),strict=True)]+MIXED.splitlines()
ARMS=(CachedMemory,WeightedMemory,Explorer,ValidatedExplorer,GlobalExplorer,ContextExplorer)


def scene(history):
    nodes=list(history.nodes.values())
    links=[]
    cues={}
    for i,line in enumerate(CASES):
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


def main():
    rng=random.Random(731)
    memo={}
    allow=lambda p:True
    limits=Limits(tokens=96000,daily=1600000,calls=24,cycles=1)
    folder=Path(sys.argv[1] if len(sys.argv)>1 else "docs")
    folder.mkdir(parents=True,exist_ok=True)
    filename="explorer.jsonl"
    visited=set()
    with tempfile.TemporaryDirectory() as tmp, (folder/filename).open("x",encoding="utf8") as out:
        seen=[set() for _ in range(len(ARMS))]
        for day in range(10):
            now=1800000000+day*86400
            states=[State(Path(tmp)/str(a),clock=lambda:now) for a in range(len(ARMS))]
            if day==0:
                for state in states:
                    web,cues=scene(seed(state))
            if day%4==0:
                visited.clear()
            for origin in rng.sample(list(cues),len(cues)):
                now+=4000
                trial=rng.randrange(2**32)
                for a,cls in enumerate(ARMS):
                    explore=a==1
                    active=web
                    if explore:
                        active=Web(list(web.nodes.values()),[Link(origin,k,k) for k in web.nodes
                                   if k.startswith("t"+origin[1:]+"-") and k not in visited])
                    row=dict(day=day+1,arm="ABCDEF"[a],origin=origin,live=0,inputs=0)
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
    main()
