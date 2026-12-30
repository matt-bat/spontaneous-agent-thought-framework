# Pilot review

Read the ordered facts for each case in semantic_trial.py. Review the shuffled questions from semantic_review.py without the arm key. Rate the question alone. Give 2 for a concrete, feasible target intervention applying the source principle with an observable target benefit. Give 1 for a plausible transfer with a missing action or benefit, or wording needing substantive repair. Give 0 for reversed roles, invented causal links, mere word overlap, incompatible resources, unsupported controls or contradiction. Repeating a known practice in the source alone cannot earn credit. Count missing outputs separately and keep all 16 attempts in the denominator.

Cases 0–3 cover familiar mechanisms, 4–9 extend beyond the previous seven rules, and 10–15 require abstention. The primary comparison is useful outcomes per attempt for the audited model versus the existing rule filter. Also count unsupported outcomes and coverage. Each arm shares an identical input pair and ceiling of four model calls, 8,192 reserved tokens and 90 seconds. Retain failures. Report all comparisons, including regressions.

## Final panel

Apply the same grades to semantic-blind.csv. The final 12 pairs in semantic_holdout.FINAL include three familiar mechanisms, five mechanisms outside the original vocabulary and four controls. Assess the intervention in the recipient setting. A measurement-only comparison or vague request to optimize a process is insufficient. The primary endpoint compares hybrid versus rules on useful questions per attempt. Count failures and explicit abstentions as missing. Cases are synthetic and authored by the developer of the rule changes. Additional independent ratings are still needed.
