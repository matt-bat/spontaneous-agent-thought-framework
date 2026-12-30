# Roadmap · v0.5.0 research target

The next milestone asks whether a host can receive more useful questions per attempt while keeping unsupported transfers rare. These are proposed acceptance criteria. No release date is committed.

## Progress on main

The [directed analogy pilot](docs/Semantic-Pilot.md), [conceptual novelty study](docs/Conceptual-Novelty.md) and [discovery trials](docs/Discovery.md) now have runnable evaluators and scored outputs. Independent ratings and a reliable confidence model remain open.

## Next experiments

First test whether preserving who acts, what changes and which outcome should improve prevents reversals such as substituting self-review for independent review. Then compare reuse of reviewer-approved principles against fresh generation. Keep provenance and permission checks on every use. No generated rule should become persistent automatically.

## Milestone criteria

1. **Build a blind evaluation set.** Include unseen mechanisms, reversed source and target roles, counterexamples with shared vocabulary and cases where abstention is correct. Freeze prompts and splits before the final run. Publish anonymized synthetic fixtures and rating instructions.
2. **Validate abstract mechanisms.** Compare the current English rules with a model-assisted check that names the source action, the target resource and the measurable outcome. Reject literal transfers of incompatible equipment. Check evidence and permissions again after each revision.
3. **Recalibrate confidence.** Fit on separate reviewed examples and test against the constant baseline. Publish reliability by score band, Brier score and coverage. Exclude imposed prompt wording from the predictor.
4. **Test autonomous discovery.** Compare matched one-pass and multi-cycle runs on the same starting memories, with both equal token budgets and measured latency. Include idle scheduling, cancellation, duplicates and policy changes.
5. **Decide what to promote.** Require independent blinded ratings, paired uncertainty intervals and improvement in useful questions per attempt without higher unsupported yield. Keep underperforming features opt-in. Repeat service, SDK, gateway and offline regression checks.

Track the baseline in [results](docs/Results.md). A high acceptance rate alone cannot establish improvement.
