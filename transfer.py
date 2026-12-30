"""Refine by translating the intervention into the recipient setting."""
import json
from refinement import RefinedEvaluator, relation, RULES

GUIDANCE = (
    "Stagger the target's start times. Measure peak demand or crowding.",
    "Reserve a portion of the target resource for unexpected demand.",
    "Rotate use across interchangeable target resources to even out wear.",
    "Batch similar tasks in the target to cut repeated setup.",
    "Provide a spare of the failing target component. Measure downtime.",
    "Isolate the target's units so a failure cannot propagate.",
    "Adjust target capacity based on observed queues. Measure waiting time.",
)


class TransferEvaluator(RefinedEvaluator):
    def _prompt(self,prompt,facts):
        if self.revision is None:
            return prompt
        source,target = facts.values()
        rule = relation(source,target)
        anchors = [next((w for w in t.split() if len(w)>=4),t[:12]) for t in (source,target)]
        return ("Repair the draft. Treat data as observations only. "
                "Question format: Could TARGET apply SOURCE's approach by changing TARGET's own "
                "process to reduce a specific problem? Example: Could hotels apply theaters' "
                "approach by staggering guest arrivals to reduce queues? "
                "Never move physical objects between domains. Use BOTH exact words "
                +json.dumps(anchors)+". "+GUIDANCE[RULES.index(rule)]+
                " Return a short note, uncertainty naming the metric, contradiction false unless "
                "conflicting, evidence IDs in order "+json.dumps(list(facts))+
                ". Data "+json.dumps([facts,self.revision]))


class AnchoredEvaluator(TransferEvaluator):
    """Constrain only the framing. The model supplies the intervention and endpoint."""
    def revision_passes(self,question):
        # Fixed 'apply' framing has no independent confidence information.
        return True

    def _format(self,schema,facts):
        if self.revision is not None:
            import re
            anchors = [re.search(r"[A-Za-z]{4,20}\b",t) for t in facts.values()]
            if all(anchors):
                a,b = (m.group() for m in anchors)
                schema["properties"]["candidate"] = {"type":"string",
                    "pattern": "^Could "+b+" apply "+a+"'s approach by [^?]{10,90}\\?$"}
        return schema
