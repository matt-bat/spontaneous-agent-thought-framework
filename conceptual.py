"""Directed application novelty for a bounded English mechanism vocabulary."""
import re
from cognition import Decision, validate
from local_model import normalized, negated
from semantic import SemanticEvaluator, words, target_specific

# An action family is separate from the nouns describing its use.
PATTERNS = {
    "verify": r"check[ -]?lists?|verification list|tick[ -]?list|preflight checks?",
    "offset": r"stagger\w*|offset\w*|spac(?:e|ing|ed) (?:out|apart)|spread\w* .{0,22}times|phased|time slots?",
    "group": r"batch\w*|group(?:ing|ed|s)? (?:similar|related|by)|bundl\w*|consolidat\w*",
    "alternate": r"rotat\w*|alternat(?:e|ing|ion|ed)|round[ -]robin|take turns",
    "reserve": r"reserv\w*|buffer\w*|spare (?:capacity|inventory|stock)|hold\w* back|safety stock",
    "pilot": r"pilot(?:ing|s|ed)?|prototyp\w*|small[ -]scale|trial run|test run|limited trial",
    "redundancy": r"back[ -]?ups?|backing up|redundan\w*|duplicate cop\w*|spare|secondary|standby",
    "visual": r"colou?r[ -]?(?:cod\w*|labels?)|colou?red labels?|colou?rs? to distinguish",
}


def mechanisms(text):
    return {key for key,pattern in PATTERNS.items()
            if re.search(r"\b(?:"+pattern+r")\b",normalized(text))}


def context(text):
    return {w[:5] for w in words(text) if not mechanisms(w) and w not in
            {"would","help","prevent","reduce","using","could","avoid","errors","improve","increase"}}


def application(q,source,target,history):
    common=mechanisms(source)&mechanisms(q)
    if not common or common & mechanisms(target):
        return None
    if any(negated(x) for x in (q,source,target)) or not target_specific(q,source,target):
        return None
    anchors=context(q)&context(target)-context(source)
    if len(anchors)<2:
        return None
    if any(common & mechanisms(old) and len(anchors & context(old))>=2 for old in history):
        return None
    return sorted(common)[0]


class ConceptEvaluator(SemanticEvaluator):
    def propose(self,source,target):
        return self.ask(
            "Transfer the technique from the source to the target. Write a precise experiment "
            "in the target setting only. Question form: Would [specific intervention] reduce "
            "[measurable target problem]? Use the technique name and exact target nouns. "
            "Do not copy equipment from the source. If the target already uses this approach "
            "or no transfer makes sense, leave fields empty. Name a short metric.",
            dict(source=source,target=target),dict(question=180,metric=90))

    def accept(self,q,source,target):
        self.concept=application(q,source,target,self.corpus)
        if not self.concept or any(normalized(q)==normalized(t) for t in self.corpus):
            self.reason="no_new_application"
            return False
        # Only exempt the two cited observations. Never exempt previous proposals.
        other=tuple(t for t in self.corpus if t in self.previous or t not in (source,target))
        if not self.novel(q,comparison=other):
            self.reason="uncertain_similarity" if self.match=="uncertain" else "duplicate"
            self.duplicates+=int(self.match!="uncertain")
            return False
        return True

    def consider(self,request):
        self.match=self.similarity=self.concept=None
        pair=request.facts[-2:]
        ids=tuple(f.id for f in pair)
        blank=Decision("No new application validated.",ids)
        if len(set(ids))!=2 or any(not f.text.strip() or negated(f.text) for f in pair):
            self.reason="ineligible_evidence"
            return blank
        source,target=(f.text for f in pair)
        result=self.propose(source,target)
        q=result["question"]
        if not valid(result) or not self.accept(q,source,target):
            if not valid(result):
                self.reason="invalid_experiment"
            return blank
        decision=Decision("Test transfer of "+self.concept,ids,q,result["metric"])
        validate(decision,ids)
        return decision


def valid(result):
    return bool(result["metric"] and result["question"].endswith("?") and
                result["question"].count("?")==1 and not negated(result["question"]))
