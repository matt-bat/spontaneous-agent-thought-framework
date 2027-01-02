"""Causal consistency checks on testable hypotheses, not empirical causal proof."""
import re
from cognition import Decision, validate
from local_model import normalized, negated
from discovery import stems
from semantic import SemanticEvaluator
from mechanism_store import retrieve, records
from worker import Halt


def conflict(source,q):
    s,x=normalized(source),normalized(q)
    opposites=(
        (r"independen|second reviewer|different person",r"\bself\b|\bown\b|same person"),
        (r"anonym|hide|conceal|blind",r"reveal|disclos|showing names|publish.*identit"),
        (r"discount|lower prices",r"rais\w* prices|increase prices"),
        (r"refundable",r"\bfine\b|penalty|non.refundable|late fee"),
        (r"reus|reclaim",r"discarding|throwing away"),
        (r"online",r"in.person only|by phone only"))
    return any(re.search(a,s) and re.search(b,x) for a,b in opposites)


def misplaced(source,target,question):
    # Physical objects of transfer verbs should be replaced by the recipient resource.
    match=re.search(r"\b(?:reuse|repurpose|rotate|place|move|reclaim|recycle) (.+?) (?:to|nearby|so that)\b",normalized(source))
    if not match or not match[1].strip():
        return False
    obj=match[1].split()[-1].rstrip("s")
    def nouns(t):
        return {w.rstrip("s") for w in re.findall(r"[a-z]+",normalized(t))}
    return len(obj)>=3 and obj in nouns(question)-nouns(target)


def causal_check(source,target,p,rule="",*,pilot=False):
    q=p["question"]
    if not all(p.values()) or not q.endswith("?") or q.count("?")!=1 or re.search(r"[\[\]{}<>]",q):
        return "incomplete"
    if not pilot and misplaced(source,target,q):
        return "copied_source_object"
    if any(negated(t) for t in (source,target,q)) or conflict(source+" "+rule,q):
        return "direction_conflict"
    if re.search(r"\b(already|currently|still use)\b",normalized(target)):
        return "existing_practice"
    if not re.search(r"\b(to|so that|thereby|by|for|helps?|allows?)\b",normalized(source)):
        return "missing_direction"
    s,t,x=map(stems,(source,target,q))
    action=stems(p["action"])
    outcome=stems(p["metric"])
    # Intervention must change something, with independent support in the source
    # or approved mechanism. An outcome word alone cannot supply both roles.
    change=(x-t)&action
    if not change or not (change & (s|stems(rule))):
        return "unlinked_action"
    target_terms=x & (t-s)
    if not target_terms or not outcome & (x|t) or len((x|outcome)&(t-s))<2:
        return "unlinked_outcome"
    if not outcome-change:
        return "circular_measure"
    return None


class CausalEvaluator(SemanticEvaluator):
    pilot=False
    original_screen=False
    store=None
    active_rule=None
    used_run=None
    draft=None

    def bind_store(self,state,web,guard):
        self.store=(state,web,guard)

    def verify_rule(self,db):
        if self.active_rule:
            _,web,guard=self.store
            if records(db).get(self.used_run)!=self.active_rule or not self.active_rule.visible(web,guard):
                raise Halt("mechanism revoked or evidence changed")

    def call(self,route,payload,allowance):
        if self.active_rule:
            with self.store[0].write() as db:
                self.verify_rule(db)
        result=super().call(route,payload,allowance)
        if self.active_rule:
            with self.store[0].write() as db:
                self.verify_rule(db)
        return result

    def select_rule(self,source,target):
        return retrieve(*self.store,source)

    def screen(self,source,target,p,rule):
        return causal_check(source,target,p,rule,pilot=self.original_screen)

    def consider(self,request):
        self.active_rule=self.used_run=self.draft=self.match=self.similarity=None
        pair=request.facts[-2:]
        ids=tuple(f.id for f in pair)
        def reject(reason):
            self.reason=reason
            return Decision("No validated causal proposal.",ids)
        if len(set(ids))!=2 or any(not f.text.strip() or negated(f.text) for f in pair):
            return reject("ineligible_evidence")
        source,target=(f.text for f in pair)
        rule=""
        data=dict(source=source,target=target)
        if self.store:
            self.active_rule=self.select_rule(source,target)
            if self.active_rule:
                self.used_run=self.active_rule.run
                rule=self.active_rule.principle
                data["reviewed_principle"]=rule
        if self.pilot:
            p=self.ask(
                "Propose a causal experiment in the TARGET only. Transfer the source technique, "
                "preserving who acts, what changes, and the direction of the effect. "
                "Use the reviewed principle when available. Action: short intervention phrase using "
                "the original technique name. Question: Would this action, compared with current "
                "practice, improve a specific target outcome? Spell out the action and exact target "
                "nouns. Metric: name the measured outcome from the question. If already in use or "
                "unrelated return empty strings.",data,dict(action=100,question=180,metric=90))
        else:
            p=self.ask(
                "Invent a concrete experiment applying the source technique to the target. "
                "Write a single question starting with Would. Keep the action verb and use the "
                "target's exact nouns. Change only the target. Preserve who performs the action "
                "and how it changes the outcome. Name an observable benefit. "
                "Use the reviewed principle if present. If already practiced or unrelated leave "
                "fields empty. After writing the question, copy the intervention into action "
                "and the measured effect into metric.",
                data,dict(question=180,action=100,metric=90))
        q=p["question"]
        self.draft=q
        reason=self.screen(source,target,p,rule)
        if reason:
            return reject(reason)
        if any(normalized(q)==normalized(t) for t in (*self.corpus,source,target)):
            return reject("exact")
        other=tuple(t for t in self.corpus if t in self.previous or t not in (source,target))
        if not self.novel(q,comparison=other):
            self.duplicates+=int(self.match!="uncertain")
            return reject("uncertain_similarity" if self.match=="uncertain" else "duplicate")
        result=Decision(p["action"],ids,q,p["metric"])
        validate(result,ids)
        return result



class LearningEvaluator(CausalEvaluator):
    learning_enabled=True
