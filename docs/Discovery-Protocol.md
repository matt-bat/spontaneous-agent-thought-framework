# Open-vocabulary mechanism pilot

Cases 0–13 in discovery_cases.py test transfers outside the eight prior families. Cases 14–21 are controls for existing actions, prior proposals, homonyms, prohibited transfers and direction. Verify zero source matches before generation. Each case has a shared 4-call, 8192-reserved-token, 90-second ceiling per generator. Keep model, sampling settings and inputs fixed. Do not tune after viewing outputs.

A uses the existing proposal prompt and MiniLM novelty. B screens that same proposal through the existing eight-family detector. C is a novel proposal from the new free-form principle prompt, after format and prior-proposal checks. D adds source-action and target grounding to C. The main comparison is D versus A on useful questions per attempt. B is a coverage check by construction, and C versus D isolates the last filter. Retain failures, withholding and all controls in the denominator.

Shuffle unique drafts and mask method names. Score 2 only for a genuinely new, feasible intervention in the target that preserves the source mechanism and names a measurable target benefit. Score 1 for plausible but incomplete transfer. Score 0 for literal equipment transfer, wrong mechanism, causal invention, restatement, repeat proposal or any emitted control. Report useful, partial, unsupported and withheld counts, control emissions and exact two-sided paired tests. One reviewer cannot establish generalization.

## Replication

The replication uses a second 22-pair panel with the same case roles and scoring rubric. The generator prompts and original screens remain unchanged. E is an additional filter designed after inspecting panel one, before grading panel two. It requires one nongeneric target anchor plus a new intervention associated with the principle or source, or two target anchors with a principle linked to the evidence. Compute it from the identical saved C proposals. Its first-panel results are exploratory. Report E's control failures as well as yield.
