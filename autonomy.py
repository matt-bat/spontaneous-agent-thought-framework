"""Autonomous origin selection and scoped application history for local agents."""
import json
import re
from conceptual import mechanisms
from exploration import GuardedExplorer, NEEDS
from local_model import normalized
from mechanism_store import records
from worker import fingerprint


def has_need(text):
    return any(re.search(pattern,normalized(text)) for pattern in NEEDS)


class OriginPolicy:
    def origins(self,web,guard,rng):
        # Never use degree, recall or history from denied paths.
        pool=[]
        for key,node in web.nodes.items():
            if not node.text.strip() or guard((key,)) is not True:
                continue
            links={dest for dest,_,edge in web.edges.get(key,())
                   if dest!=key and edge.confidence>0 and web.nodes[dest].text.strip()
                   and guard((dest,)) is True and guard((key,dest)) is True}
            if not links:
                continue
            text=normalized(node.text)
            technique=bool(re.search(r"\b(to|so that|thereby|by|helps?|allows?)\b",text))
            viable=any(has_need(web.nodes[d].text) for d in links)
            score=2*technique+viable
            visits=[self.history.get(fingerprint(web,(key,d)),(0,0)) for d in sorted(links)]
            pressure=sum(n*2**(-max(0,self.now-t)/604800) for n,t in visits)/len(links)
            weight=(.5+node.recall)/(1+pressure)**2
            pool.append((score,any(n==0 for n,t in visits),key,weight))
        if not pool:
            return ()
        # Prefer evidenced interventions. Keep a fallback for unstructured graphs.
        candidates=[x for x in pool if x[0]>=2] or pool
        if any(x[1] for x in candidates):
            candidates=[x for x in candidates if x[1]]
        return tuple(rng.choices([x[2] for x in candidates],
                                 [x[3]*(1+x[0]) for x in candidates],k=1))


FAMILIES={
    "reuse":r"\b(reus|repurpos|recycl|reclaim|upcycl)",
    "hide":r"\b(anonym|mask|conceal|blind|hid(?:e|ing)|remov\w* identit)",
    "check":r"\b(independent|verif|double.check|second (?:review|check)|different person)",
    "notify":r"\b(remind|alert|notif|prompt)",
    "adjust":r"\b(adjust|height)",
    "subscribe":r"\b(subscri|recurring)",
    "proximity":r"\b(near|closer|within reach|close to)",
    "register":r"\b(online|digital|advance) (?:pre.)?(?:regist|book|enrol|check)",
}


def application_key(source,target,question):
    def types(text):
        return mechanisms(text)|{k for k,p in FAMILIES.items() if re.search(p,normalized(text))}
    q=types(question)
    shared=q & types(source)
    action=tuple(sorted(shared or q))
    # Unknown mechanisms only collapse exact wording. Retain the application context.
    return normalized(target),action or ("literal",normalized(question))


class AutonomousExplorer(OriginPolicy,GuardedExplorer):
    def screen(self,source,target,p,rule):
        reason=super().screen(source,target,p,rule)
        if reason:
            return reason
        signature=application_key(source,target,p["question"])
        state,web,guard=self.store
        with state.write() as db:
            self.budget.verify(db)
            approved=records(db)
            rows=db.execute("""SELECT i.proposal,f.fingerprint,u.parent FROM inbox i
                JOIN feedback f ON f.run=i.run LEFT JOIN mechanism_use u ON u.child=i.run
                ORDER BY i.created DESC,i.rowid DESC LIMIT 4096""")
            for raw,digest,parent in rows:
                self.budget.remaining()
                old=json.loads(raw)
                ids=tuple(old["evidence"])
                if len(ids)<2 or not old.get("candidate"):
                    continue
                if not all(k in web.nodes and guard((k,)) is True for k in ids):
                    continue
                if not all(guard(ids[:i]) is True for i in range(1,len(ids)+1)):
                    continue
                if fingerprint(web,ids)!=digest:
                    continue
                if parent and (parent not in approved or not approved[parent].visible(web,guard)):
                    continue
                if normalized(web.nodes[ids[-1]].text)!=signature[0]:
                    continue
                if application_key(web.nodes[ids[-2]].text,web.nodes[ids[-1]].text,old["candidate"])==signature:
                    self.duplicates+=1
                    return "prior_application"
        return None
