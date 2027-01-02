"""Opt-in exploration over authorized wave candidates."""
import re
from adaptive_memory import CachedMemory
from discovery import stems
from local_model import normalized
from worker import fingerprint

# Similar needs share evidence across domains. Unknown needs use lexical overlap.
NEEDS=(
    r"bias|favou?ri|prestige",
    r"error|mistake|incorrect|inaccura|discrep|miscount",
    r"forget|overdue|missed|deadline|overlook",
    r"queue|waiting|crowded|long lines",
    r"waste|discard|throw away",
    r"revenue|income|sales|donation",
    r"discomfort|neck|back pain|too high|too low",
    r"walk|fetch|reach|too far",
)


def affinity(target):
    def needs(text):
        return {i for i,p in enumerate(NEEDS) if re.search(p,normalized(text))}
    group=needs(target)
    terms=stems(target)-{"stru","freq","ofte","inco","diff"}
    def compare(other):
        categories=needs(other)
        if group and categories:
            return len(group & categories)/len(group | categories)
        shared=terms & stems(other)
        return min(1.,len(shared)/3) if len(shared)>=2 else 0.
    return compare


def transfer_error(source,target,q):
    q=normalized(q)
    source,target=normalized(source),normalized(target)
    actor=re.match(r"(?:the |a |an )?([a-z]{4,})\b",source)
    if actor and actor[1].endswith("s") and actor[1] not in target:
        if re.search(r"\b"+re.escape(actor[1])+r"\b",q):
            return "copied_actor"
    if re.search(r"\b(?:apply|applying) the (?:source technique|reviewed principle) (?:to|of changing)|change the target from",q):
        return "meta_question"
    terms=stems(target)-{"stru","freq","ofte","expe","repo","diff","face","have"}
    if not (terms & stems(q) - stems(source)):
        return "missing_recipient"
    beneficiary=re.search(r"\bfor ([a-z]{4,}s)\.?$",source)
    if beneficiary and beneficiary[1] not in target and re.search(r"\bfor "+beneficiary[1]+r"\b",q):
        return "copied_beneficiary"
    # A named instrument from the source is not evidence of target transfer.
    if len((stems(q)&stems(source))-stems(target))>=3 and len(terms&stems(q))<2:
        return "source_dominates"
    if re.search("error|mistake|incorrect|inaccura",target) and re.search("remind|alert",q):
        if not re.search("check|verif|compar|inspect|review|audit",q):
            return "unexplained_effect"
    if re.search("forget|overdue|deadline",target) and not re.search(
            "forget|remind|alert|notif|prompt|deadlin|on time|remember|miss|timely",q):
        return "wrong_effect"
    return None


class Explorer(CachedMemory):
    explore=True

    def bind_store(self,state,web,guard):
        super().bind_store(state,web,guard)
        self.pending=[]
        self.now=state.clock()
        with state.write() as db:
            self.history=dict((k,(n,t)) for k,n,t in db.execute(
                "SELECT digest,attempts,last_seen FROM route_visits"))
        self.ratings={}
        for item in reversed(state.recent(web,guard)):
            ids=item["decision"]["evidence"]
            self.ratings[fingerprint(web,ids[-2:])]=item["rating"]

    def prioritize(self,weights):
        _,web,guard=self.store
        scored={}
        for route,mass in weights.items():
            prefix,dest=route
            ids=(prefix[-1],dest)
            digest=fingerprint(web,ids)
            n,last=self.history.get(digest,(0,0))
            # Return to old paths as observations age. Preserve wave preference.
            effective=n*2**(-max(0,self.now-last)/604800)
            penalty={None:1,"useful":.7,"duplicate":.12,"dismissed":.25}[self.ratings.get(digest)]
            scored[route]=(n,mass**.5*penalty/(1+effective)**2)
        fresh=any(n==0 and w>0 for n,w in scored.values())
        return {r:w for r,(n,w) in scored.items() if not fresh or not n}

    def consider(self,request):
        ids=tuple(f.id for f in request.facts)
        result=super().consider(request)
        self.pending.append(ids)
        return result

    def save_visits(self,db):
        _,web,guard=self.store
        for ids in self.pending:
            if all(guard(ids[:i]) is True for i in range(1,len(ids)+1)):
                digest=fingerprint(web,ids[-2:])
                db.execute("""INSERT INTO route_visits VALUES(?,1,?)
                    ON CONFLICT(digest) DO UPDATE SET attempts=min(100,attempts+1),
                    last_seen=excluded.last_seen""",(digest,self.now))
        db.execute("""DELETE FROM route_visits WHERE digest IN (
            SELECT digest FROM route_visits ORDER BY last_seen DESC,rowid DESC LIMIT -1 OFFSET 4096)""")


class ValidatedExplorer(Explorer):
    def screen(self,source,target,p,rule):
        return transfer_error(source,target,p["question"]) or super().screen(source,target,p,rule)


class ContextExplorer(ValidatedExplorer):
    weighted=True
    def context(self,target):
        return affinity(target)


class GlobalExplorer(ValidatedExplorer):
    weighted=True


def direction_error(source,question):
    """Reject interventions that invert resource flow or hide the wrong role."""
    s,q=map(normalized,(source,question))
    if re.search(r"\b(?:reus|repurpos|recycl|reclaim)",s):
        disposal=r"(?:discard(?:s|ing)?|throw(?:s|ing)? away|dump(?:s|ing)?)"
        if re.search(r"\b(?:to|should|must|by) "+disposal+r"\b",q) or re.search(
                r"^would (?:the )?[a-z]+ "+disposal+r"\b.*\b(?:by|instead of)\b",q):
            return "reversed_resource_flow"
    if re.search(r"\b(?:mask|conceal|hide|remov)",s) and re.search(
            r"\b(?:author|applicant|entrant|nominee|candidate)",s):
        if re.search(r"\b(?:reviewers?|judges?|evaluators?) (?:are |is |being )?(?:masked|hidden|anonymous)\b"
                     r"|\b(?:masking|hiding|anonymizing) (?:the )?(?:reviewers?|judges?|evaluators?)\b",q):
            return "masked_evaluator"
    return None


class GuardedExplorer(ContextExplorer):
    def screen(self,source,target,p,rule):
        return direction_error(source,p["question"]) or super().screen(source,target,p,rule)
