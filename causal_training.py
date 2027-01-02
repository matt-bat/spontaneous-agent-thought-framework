"""Reviewed examples from earlier discovery trials, separate from the new panel."""
import json
from dataclasses import asdict
from pathlib import Path
from cognition import Decision
from thought_layer import Node,Web
from worker import fingerprint
from mechanism_store import approve
from discovery_cases import CASES as FIRST
from discovery_repeat import CASES as SECOND

# Reviewer-written abstractions curated for synthetic testing only.
CARDS=[
    (0,0,["hide","anonymous","conceal"],"Remove identity cues before scoring to reduce favoritism and social pressure."),
    (0,7,["independent"],"Have a different person independently verify each entry to reduce undetected errors."),
    (0,6,["frequently used","within reach"],"Place frequently used resources close to the user to shorten walking distance."),
    (1,3,["reuse","repurpose"],"Reuse leftover materials for later work to reduce waste."),
    (1,8,["reminders","deadline alerts"],"Send reminders before the due time to reduce forgotten commitments."),
    (1,9,["online"],"Offer online registration before arrival to shorten physical queues."),
    (1,10,["adjustable"],"Adjust height to suit each user to reduce discomfort."),
    (1,13,["subscriptions"],"Use recurring subscriptions to stabilize unpredictable income.")]


def seed(state):
    nodes=[]
    folder=Path(__file__).parent/"docs"
    for panel,i,keys,principle in CARDS:
        pair=(FIRST,SECOND)[panel][i]
        run=f"review-{panel}-{i}"
        ids=(run+"a",run+"b")
        nodes.extend(Node(k,k,None,(0,0,0),text=t) for k,t in zip(ids,pair))
        web=Web(nodes,[])
        path=folder/("discovery-"+("replication-" if panel else "")+"discover.jsonl")
        row,=[r for r in map(json.loads,path.read_text(encoding="utf8").splitlines()) if r["id"]==i]
        assert "D" in row["accepted"]
        decision=Decision(row["principle"],ids,row["question"],row["metric"])
        with state.write() as db:
            db.execute("INSERT INTO inbox VALUES(?,?,?,?)",(run,"synthetic",state.clock(),json.dumps(asdict(decision))))
            db.execute("INSERT INTO feedback VALUES(?,?,?)",(run,fingerprint(web,ids),"useful"))
        approve(state,web,lambda p:True,run,keys,principle)
    return web
