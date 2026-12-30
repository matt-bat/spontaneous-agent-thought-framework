# Roadmap · v0.5.0 research target

The next milestone asks whether a host can receive more useful questions per attempt while keeping unsupported transfers rare. These are proposed acceptance criteria. No release date is committed.

1. **Build a blind evaluation set.** Include unseen mechanisms, reversed source and target roles, counterexamples with shared vocabulary and cases where abstention is correct. Freeze prompts and splits before the final run. Publish anonymized synthetic fixtures and rating instructions.
2. **Validate abstract mechanisms.** Compare the current English rules with a model-assisted check that names the source action, the target resource and the measurable outcome. Reject literal transfers of incompatible equipment. Check evidence and permissions again after each revision.
3. **Recalibrate confidence.** Fit on separate reviewed examples and test against the constant baseline. Publish reliability by score band, Brier score and coverage. Exclude imposed prompt wording from the predictor.
4. **Test autonomous discovery.** Compare matched one-pass and multi-cycle runs on the same starting memories, with both equal token budgets and measured latency. Include idle scheduling, cancellation, duplicates and policy changes.
5. **Decide what to promote.** Require independent blinded ratings, paired uncertainty intervals and improvement in useful questions per attempt without higher unsupported yield. Keep underperforming features opt-in. Repeat service, SDK, gateway and offline regression checks.

Track the baseline in [results](docs/Results.md). A high acceptance rate alone cannot establish improvement.
