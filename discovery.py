"""Open vocabulary, evidence-linked candidate mechanisms. No automatic promotion."""
import re
from cognition import Decision, validate
from local_model import normalized, negated
from semantic import SemanticEvaluator, words

STOP=set("""this that these those what which will could would should from with have their using
use uses approach method problem specific technique system reduce prevent improve make more
less increase decrease affect change help benefit target source implementation effective
when into during while avoid action results through effect before after between similar""".split())


def stems(text):
    """Short content roots only for evidence checks, never as a mechanism dictionary."""
    return {w[:4] for w in words(text)-STOP}


def bridge(source,target,proposal,history):
    """Require an action link across contexts, and two independent target anchors."""
    q=proposal["question"]
    if re.search(r"[\[\]{}<>]",q) or any(negated(t) for t in (source,target,q)):
        return "invalid_frame"
    if re.search(r"\b(already|currently|still use|continue to use)\b",normalized(target)):
        return "existing_practice"
    if not re.search(r"\b(to|so that|thereby|by|for|helps?|allows?)\b",normalized(source)):
        return "missing_direction"
    s,t,m,x=map(stems,(source,target,proposal["principle"],q))
    anchors=(t-s)&x
    if len(anchors)<2:
        return "target_evidence"
    # The principle has to connect evidence on both sides. A shared content
    # stem can also link a paraphrased principle back to the experiment.
    action=(s-t)&x
    if not (action and m & (s|x) or (m & (s-t) and m & (x-t))):
        return "missing_bridge"
    if not x-t:
        return "restatement"
    if any(len(stems(old)&anchors)>=2 and stems(old)&(action|(m-t)) for old in history):
        return "known_application"
    return None


class DiscoveryEvaluator(SemanticEvaluator):
    """Generate a principle and a recipient-side experiment in a single bounded call."""
    screen=staticmethod(bridge)

    def consider(self,request):
        self.draft=self.match=self.similarity=None
        self.proposal={}
        pair=request.facts[-2:]
        ids=tuple(f.id for f in pair)
        def reject(reason):
            self.reason=reason
            return Decision("No supported new mechanism.",ids)
        if len(set(ids))!=2 or any(not f.text.strip() or negated(f.text) for f in pair):
            return reject("ineligible_evidence")
        source,target=(f.text for f in pair)
        p=self.ask(
            "Find a general principle behind the source solution. Name the action and why it works "
            "in a short phrase. Invent a concrete experiment applying that action in the target. "
            "Write one question starting with Would. Keep the action verb, use the target's exact "
            "nouns and name an observable benefit. Only change the target. Do not mention the "
            "source setting or move its equipment. Give a short measurement. If unsupported or "
            "already practiced, return empty strings.",dict(source=source,target=target),
            dict(principle=120,question=180,metric=90))
        self.proposal=p
        q=p["question"]
        if not all(p.values()) or q.count("?")!=1 or not q.endswith("?"):
            return reject("incomplete_experiment")
        if any(normalized(q)==normalized(t) for t in (*self.corpus,source,target)):
            return reject("exact")
        other=tuple(t for t in self.corpus if t in self.previous or t not in (source,target))
        if not self.novel(q,comparison=other):
            self.duplicates+=int(self.match!="uncertain")
            return reject("uncertain_similarity" if self.match=="uncertain" else "duplicate")
        self.draft=q
        reason=self.screen(source,target,p,other)
        if reason:
            return reject(reason)
        result=Decision(p["principle"],ids,q,p["metric"])
        validate(result,ids)
        return result


def flexible_bridge(source,target,p,history):
    """Accept a paraphrased action if the inferred principle grounds the experiment."""
    q=p["question"]
    if any(negated(t) for t in (source,target,q)) or re.search(r"[\[\]{}<>]",q):
        return "invalid_frame"
    if re.search(r"\b(already|currently|still use|continue to use)\b",normalized(target)):
        return "existing_practice"
    if not re.search(r"\b(to|so that|thereby|by|for|helps?|allows?)\b",normalized(source)):
        return "missing_direction"
    s,t,m,x=map(stems,(source,target,p["principle"],q))
    anchors=(t-s)&x
    # Require a concrete recipient term. Exclude generic outcomes.
    if not (anchors-{"time","wast","cost","erro","late","lost","crow","dela","loss"}):
        return "target_evidence"
    if not (x-t):
        return "restatement"
    action=(x-t)&(s|m)
    if not action and not (len(anchors)>=2 and m & (s|t)):
        return "missing_bridge"
    if any(len(stems(old)&anchors)>=2 and stems(old)&(action|(m-t)) for old in history):
        return "known_application"
    return None


class FlexibleDiscovery(DiscoveryEvaluator):
    screen=staticmethod(flexible_bridge)
