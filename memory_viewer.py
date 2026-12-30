"""Export an offline, self-contained 3D view of one permitted snapshot."""
import argparse
import json
import math
from paired_benchmark import report, distributions, draw, attach_review
from pathlib import Path

from benchmark import FACTS, MODES, SEEDS, graphs, summary
from memory import Memory
from thought_layer import Node, Link, Web

ROOT = Path(__file__).resolve().parent
DETAILS = [
    ["Power demand", "Start delay", "Heat cycle", "Cooling time"],
    ["Load spike", "Client retry", "Queue length", "Backoff"],
    ["Route rotation", "Soil pressure", "Foot traffic", "Row spacing"],
    ["Return desk", "Loan expiry", "Wait time", "Renewal"],
    ["Platform flow", "Headway", "Departures", "Capacity"],
    ["Walk-ins", "Time slots", "Triage", "Buffer time"]]


def example():
    nodes, links = [], []
    for i,(key,text) in enumerate(FACTS.items()):
        angle = i*math.pi/3 - math.pi*.83
        x,y,z = 5*math.cos(angle), 4.5*math.sin(angle), 1.9*(-1)**i
        nodes.append(Node(key,key.title(),None,(x,y,z),.59+.06*i,text))
        for j,label in enumerate(DETAILS[i]):
            a = angle + [.7, -1.2, 2.4, 3.8][j]
            dest = key+str(j)
            parent = key if j < 3 else key+"1"
            nodes.append(Node(dest,label,parent,(x+2*math.cos(a),y+2*math.sin(a),z+(-1)**j),
                              .4+.1*j))
            links.append(Link(parent,dest,dest))
        for j in range(3):
            links.append(Link(key+str(j),key+str(j+1),key+"local"+str(j)))
    keys = list(FACTS)
    for i,k in enumerate(keys):
        for offset in [1,2]:
            neighbor = keys[(i+offset)%len(keys)]
            links.append(Link(k,neighbor,k+neighbor))
            links.append(Link(k+str(offset),neighbor+"3",k+neighbor+"detail"))
    return Web(nodes,links)


def serialize(web, include_text=False):
    if not 0 < len(web.nodes) <= 1000:
        raise ValueError("choose a nonempty snapshot with at most 1000 authorized nodes")
    nodes, edges = [], []
    for k,n in web.nodes.items():
        root, depth = n, 0
        while root.parent is not None:
            root = web.nodes[root.parent]
            depth += 1
        nodes.append(dict(id=k,name=n.concept,parent=n.parent,root=root.id,depth=depth,
                          xyz=n.xyz,recall=n.recall,text=n.text if include_text else "",
                          weights=list(web.probabilities([k],lambda p:True).items())))
        for b,_,edge in web.edges.get(k,()):
            if k < b:
                edges.append([k,b,edge.confidence])
    return {"nodes":nodes,"edges":edges}


def trials(path):
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines()]
    expected = {(m,k,i) for m in MODES for k in FACTS for i in SEEDS}
    if len(rows) != len(expected) or {(r["mode"],r["start"],r["seed"]) for r in rows} != expected:
        raise ValueError("expected a complete paired benchmark")
    rows.sort(key=lambda r:(list(FACTS).index(r["start"]),r["seed"]))
    return dict(rows=rows,summary=summary(rows))


def paired_view(path,review=None):
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines()]
    if review:
        attach_review(rows,review)
    metrics = report(rows)
    dist = distributions()
    ids = {(a,b):i for i,r in enumerate(rows) for a,b in [r["facts"]]}
    cases = []
    for start in FACTS:
        for seed in range(100):
            choice = {m:ids[start,draw(dist[m][start],seed)] for m in MODES}
            cases.append(dict(start=start,seed=seed,choices=choice))
    cases.sort(key=lambda c: (c["choices"]["wave"]==c["choices"]["weighted"],
                             len(set(c["choices"].values()))==1))
    return dict(metrics=metrics,cases=cases,rows=rows)


def export(destination, snapshot=None, include_text=False, pilot=None, baseline=None, paired=None, review=None, service=False):
    if service:
        if snapshot or include_text or pilot or baseline or paired or review:
            raise ValueError("service export is standalone and excludes memory text")
        from thought_sdk import Client
        data = Client().atlas()
        data["name"] = "Local service snapshot"
    elif snapshot:
        data = serialize(Memory.load(snapshot).view(layout=True),include_text)
        data["name"] = "Filtered snapshot"
    else:
        data = serialize(example(),True)
        data["name"] = "Illustrative graph"
        if pilot:
            data["pilot"] = trials(pilot)
            data["benchmarkGraph"] = serialize(graphs()["wave"],True)
            if paired:
                data["paired"] = paired_view(paired,review)
            if baseline:
                data["baseline"] = trials(baseline)
    payload = json.dumps(data,ensure_ascii=True,allow_nan=False).replace("<","\\u003c")
    template = (ROOT/"viewer.html").read_text(encoding="utf8")
    with Path(destination).open("x",encoding="utf8") as output:
        output.write(template.replace("__MEMORY_DATA__",payload))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--snapshot",type=Path)
    parser.add_argument("--include-text",action="store_true")
    parser.add_argument("--pilot",type=Path)
    parser.add_argument("--baseline",type=Path)
    parser.add_argument("--paired",type=Path)
    parser.add_argument("--review",type=Path)
    parser.add_argument("--service",action="store_true")
    export(**vars(parser.parse_args()))
