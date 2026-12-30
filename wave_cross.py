"""Optional semantic profile. Keep the same allowed edges, change how waves travel."""
from collections import Counter
from math import fsum
import re
from statistics import median

from adaptive_wave import AdaptiveWeb, Profile
from local_model import unit
from thought_layer import Web, Link


def redact_topics(texts):
    """Neutralize recurring lead subjects in short English facts, before embedding."""
    subjects = {}
    for key,text in texts.items():
        found = re.match(r"^\s*(?:(?:a|an|the)\s+)?([a-z]{3,})\b",text,re.I)
        if found:
            subjects[key] = found[1].casefold()
    counts = Counter(subjects.values())
    terms = {w for w in counts if counts[w] >= 2}
    cleaned = {}
    for k,t in texts.items():
        if k in subjects and subjects[k] in terms:
            t = re.sub(r"\b"+re.escape(subjects[k])+r"\b","",t,flags=re.I)
            t = re.sub(r"^\s*(a|an|the)\s+","",t,flags=re.I)
        cleaned[k] = " ".join(t.split()) or texts[k]
    return cleaned


def encode(texts,model):
    vectors = {}
    keys = sorted(texts)
    for start in range(0,len(keys),8):
        ids = keys[start:start+8]
        result = model.call("embed",{"model":"all-minilm:22m","input":[texts[k] for k in ids],
                                    "truncate":False},512*len(ids))
        for k,v in zip(ids,result["embeddings"],strict=True):
            vectors[k] = unit(v)
    return vectors


def scores(base,vectors):
    affinities = {}
    for a in base.nodes:
        for b,_,_ in base.edges.get(a,()):
            if b>a and a in vectors and b in vectors:
                similarity = fsum(x*y for x,y in zip(vectors[a],vectors[b],strict=True))
                affinities[a,b] = similarity
    return affinities


class CrossWave(AdaptiveWeb):
    """Semantic travel time plus spatial attenuation from an auxiliary layout graph."""
    def __init__(self,base,affinities,profile,semantic_gain):
        self.semantic_gain = semantic_gain
        self.affinities = affinities
        # Fit the geometry on the strongest incident associations only. Traversal
        # below still uses every original permitted edge and its original evidence.
        active = set()
        for a in base.nodes:
            neighbors = set()
            for b,_,_ in base.edges.get(a,()):
                key = tuple(sorted((a,b)))
                if key in affinities:
                    neighbors.add((affinities[key],key))
            for _,key in sorted(neighbors,reverse=True)[:3]:
                active.add(key)
        links = [Link(a,b,str(i),max(0.,min(1.,affinities[a,b])))
                 for i,(a,b) in enumerate(sorted(active))]
        super().__init__(Web(list(base.nodes.values()),links),profile)
        self.edges = base.edges
        self.sim = base.sim

    def _arrival_scores(self,hits,seed_mode):
        times = {b:h[0] for b,h in hits.items()}
        scale = median(times.values())
        result = {}
        for dest,hit in hits.items():
            key = tuple(sorted((dest,hit[-1][-1])))
            similarity = self.affinities.get(key,0.)
            radial = min(3.,times[dest]/scale) if scale>1e-10 else 0.
            result[dest] = similarity*self.semantic_gain - self.profile.strength*radial
        return result


CROSS = Profile(8,8,0)


def topology(web):
    """Digest excludes recall and geometry, which are allowed to change per run."""
    import hashlib
    import json
    nodes = sorted((k,n.text,n.concept,n.parent) for k,n in web.nodes.items())
    links = sorted((k,b,e.evidence,e.confidence) for k in web.nodes
                   for b,_,e in web.edges.get(k,()) if k<b)
    return hashlib.sha256(json.dumps([nodes,links],ensure_ascii=True).encode()).hexdigest()


def index_data(web, model):
    texts = {k:n.text for k,n in web.nodes.items() if n.text.strip()}
    if not 2 <= len(texts) <= 128:
        raise ValueError("index supports 2..128 populated, authorized memories")
    affinities = scores(web,encode(redact_topics(texts),model))
    return {"version":1,"graph":topology(web),
            "scores":[[a,b,v] for (a,b),v in sorted(affinities.items())]}


def indexed(web, data):
    from math import isfinite
    if data.get("version") != 1 or data.get("graph") != topology(web):
        raise ValueError("cross-topic index does not match current authorized graph")
    expected = {(a,b) for a in web.nodes for b,_,_ in web.edges.get(a,()) if a<b
                and web.nodes[a].text.strip() and web.nodes[b].text.strip()}
    affinities = {}
    for a,b,score in data["scores"]:
        if ((a,b) not in expected or (a,b) in affinities or type(score) not in (float,int)
                or not isfinite(score) or abs(score)>1.000001):
            raise ValueError("invalid similarity index")
        affinities[a,b] = score
    if not affinities or set(affinities) != expected:
        raise ValueError("incomplete index")
    return CrossWave(web,affinities,CROSS,8)


if __name__=="__main__":
    import argparse
    import json
    from pathlib import Path
    from threading import Event
    from memory import Memory
    from local_model import LocalEvaluator
    from worker import Budget, Limits, State
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--database",required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a new output file")
    graph = Memory.load(args.snapshot).view()
    state = State(args.database)
    limits = Limits(tokens=65536,calls=16,seconds=180)
    owner = state.claim(limits,False)
    try:
        budget = Budget(state,owner,limits,Event())
        data = index_data(graph,LocalEvaluator(budget,[]))
        indexed(graph,data)
        budget.check()
        with args.output.open("x",encoding="utf8") as out:
            json.dump(data,out)
        print("Index ready",budget.reported,"reported tokens,",budget.tokens,"reserved")
    finally:
        with state.write() as db:
            db.execute("UPDATE worker SET owner='', expires=0 WHERE owner=?",(owner,))
