"""Opt-in local retrieval and conservative review of lexical false negatives."""
import math
import re
from causal import LearningEvaluator, causal_check
from discovery import stems
from local_model import unit,normalized,negated
from mechanism_store import records
from worker import Halt


def similarity(a,b):
    return math.fsum(x*y for x,y in zip(a,b,strict=True))


def embed(model,texts):
    result=model.call("embed",dict(model="all-minilm:22m",input=texts,truncate=False),
                      512*len(texts))
    rows=result.get("embeddings")
    if not isinstance(rows,list) or len(rows)!=len(texts):
        raise ValueError("missing semantic vector")
    vectors=[unit(row) for row in rows]
    if len({len(v) for v in vectors})!=1:
        raise ValueError("inconsistent semantic dimensions")
    return vectors


def pick(source,target,options,vectors,*,confidence=None):
    s,t,*cards=vectors
    ranks=[]
    for rule,v in zip(options,cards,strict=True):
        exact=any(re.search(r"\b"+re.escape(key)+r"\b",normalized(source))
                  for key in rule.triggers)
        score=.82*similarity(s,v)+.18*similarity(t,v)+.10*exact
        if confidence and score>=.32:
            # Do not promote an unrelated mechanism past the relevance floor.
            score+=.36*(confidence.get(rule.run,.5)-.5)
        ranks.append((score,rule))
    ranks.sort(key=lambda r:-r[0])
    best,rule=ranks[0]
    gap=best-ranks[1][0] if len(ranks)>1 else 1.
    return (rule if best>=.32 and gap>=.04 else None),dict(best=best,margin=gap)


class SemanticMemory(LearningEvaluator):
    def select_rule(self,source,target):
        self.scores={}
        state,web,guard=self.store
        with state.write() as db:
            options=[r for r in records(db).values() if r.visible(web,guard)]
        if not options:
            return None
        # Score the complete authorized set or fall back to the existing lookup.
        budget=self.budget
        if (512*(2+len(options))+2048>budget.limits.tokens-budget.tokens or
                budget.calls+2>budget.limits.calls or
                any(len(t.encode())>480 for t in (source,target))):
            self.scores["fallback"]=True
            return super().select_rule(source,target)
        texts=[source,target]+[r.principle+" "+" ".join(r.triggers) for r in options]
        vectors=embed(self,texts)
        with state.write() as db:
            live=records(db)
            if any(live.get(r.run)!=r or not r.visible(web,guard) for r in options):
                raise Halt("mechanism eligibility changed")
        rule,self.scores=pick(source,target,options,vectors)
        return rule


class RescueOnly(LearningEvaluator):
    def screen(self,source,target,p,rule):
        reason=causal_check(source,target,p,rule)
        if reason not in ("unlinked_action","unlinked_outcome","circular_measure"):
            return reason
        q=p["question"]
        action,metric=p["action"],p["metric"]
        s,t,x=map(stems,(source,target,q))
        if (negated(action) or negated(metric) or not (x-t)
                or not (x & (t-s)) or len((x|stems(metric)) & t)<2
                or not stems(metric) or not stems(action)
                or normalized(action)==normalized(metric)):
            return reason
        texts=[source,target,q,action,metric]+([rule] if rule else [])
        if (self.budget.calls>=self.budget.limits.calls or
                self.budget.tokens+len(texts)*512>self.budget.limits.tokens
                or any(len(t.encode())>480 for t in texts)):
            return reason
        vs,vt,vq,va,vm,*vr=embed(self,texts)
        link=max(similarity(va,vs),similarity(va,vr[0]) if vr else -1)
        evidence=dict(action=link,question_action=similarity(vq,va),
                      question_target=similarity(vq,vt),metric=similarity(vm,vt),
                      question_metric=similarity(vm,vq))
        self.scores={**getattr(self,"scores",{}),**evidence}
        lexical=bool((x-t)&(s|stems(rule))&stems(action))
        if (evidence["question_target"]>=.40 and evidence["question_action"]>=.45
                and evidence["question_metric"]>=.35 and evidence["metric"]>=.22
                and (link>=.38 or lexical) and similarity(va,vm)<.93):
            return None
        return reason


class MatchedMemory(SemanticMemory,RescueOnly):
    """Retrieve approved mechanisms by meaning, then review soft mismatches."""


class RoleMemory(MatchedMemory):
    """Stricter actor checks plus repair of miscopied intervention fields."""
    def screen(self,source,target,p,rule):
        from causal import conflict
        from semantic import PROBLEM
        q=normalized(p["question"])
        if conflict(source+" "+rule,p["action"]) and not re.search(
                r"\b(?:instead of|rather than|replac\w*|different person)\b",q):
            return "actor_conflict"
        # Neutral observations with no unmet need are not a license to invent one.
        need=r"\b(?:forget\w*|overlook\w*|discard\w*|uncertain|unpredictable|discomfort|difficult|bias\w*|favou?r\w*|struggl\w*|throw away|too|cold|overheat\w*|rarely|inconsistent|overdue|crowded|empty|full|far)\b"
        if not (PROBLEM.search(normalized(target)) or re.search(need,normalized(target))):
            return "no_target_need"
        reason=super().screen(source,target,p,rule)
        if reason not in ("unlinked_action","unlinked_outcome"):
            return reason
        # A short action field sometimes contains just the subject. Require the
        # proposed change itself before the outcome clause, backed by evidence.
        before=re.split(r"\b(?:reduce|improve|increase|decrease|prevent|simplify|avoid)\b",q,1)[0]
        change=(stems(before)-stems(target)) & (stems(source)|stems(rule))
        if (change and len(stems(q)&stems(target))>=2
                and stems(p["metric"]) & (stems(q)|stems(target)) - change
                and re.search(r"\b(?:reduce|improve|increase|decrease|prevent|simplify|avoid)\b",q)):
            p["action"]=before.removeprefix("would ").strip()[:100]
            return None
        return reason
