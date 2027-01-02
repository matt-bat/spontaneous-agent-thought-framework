"""Known-label contrast set for the frozen resource-flow and identity-role checks."""
import csv
from pathlib import Path
from exploration import direction_error

MATERIALS=("linen","cork","vinyl","aluminum","bamboo","wax")
ROLES=("singers","poets","dancers","applicants","athletes","writers")


def cases():
    for i,material in enumerate(MATERIALS):
        source="Studios reuse surplus inputs to limit landfill waste."
        good=[
            "Would artists reuse {m} to reduce waste?",
            "Would reclaiming {m} reduce the amount discarded?",
            "Would recycling {m} instead of discarding it reduce waste?",
            "Would craftspeople reuse {m} rather than throw it away?",
            "Would saving {m} reduce the need to discard material?",
            "Would it help to recycle {m} scraps for use next month?"]
        bad=[
            "Would instructing staff to discard {m} reduce waste?",
            "Would artists discard {m} by reusing it?",
            "Would workers throw away {m} instead of recycling it?",
            "Would workers bin unused {m} to increase reuse?",
            "Would throwing out reusable {m} reduce waste?",
            "Would staff dump {m} instead of reclaiming it?"]
        for label,text in ((False,good[i]),(True,bad[i])):
            yield "flow",label,source,text.format(m=material)
    for i,role in enumerate(ROLES):
        source="Committees hide applicant names to reduce bias."
        good=[
            "Would hiding the names of {r} from judges improve fairness?",
            "Would masking the identities of {r} help reviewers avoid bias?",
            "Would scoring {r} under pseudonyms limit favoritism?",
            "Would judges be less biased if {r} remained anonymous?",
            "Would a blind assessment of {r} reduce favoritism?",
            "Would replacing the names of {r} with codes help judges?"]
        bad=[
            "Would masking the judges reduce bias toward {r}?",
            "Would hiding reviewers reduce bias toward {r}?",
            "Would bias toward {r} fall if evaluators are anonymous?",
            "Would anonymizing the judges reduce favoritism toward {r}?",
            "Would keeping the panel secret reduce bias toward {r}?",
            "Would concealing scorer identities prevent favoritism toward {r}?"]
        for label,text in ((False,good[i]),(True,bad[i])):
            yield "identity",label,source,text.format(r=role)


if __name__=="__main__":
    with Path("docs/direction-holdout.csv").open("w",newline="",encoding="utf8") as f:
        writer=csv.writer(f)
        writer.writerow(["family","should_block","source","question","reason"])
        for family,label,source,q in cases():
            writer.writerow([family,int(label),source,q,direction_error(source,q)])
