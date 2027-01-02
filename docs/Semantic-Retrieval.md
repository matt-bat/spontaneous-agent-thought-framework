# Semantic mechanism retrieval and causal validation

This v0.5.0 development preview adds --semantic-learn. It replaces --learn for that run and can be combined with --wave controlled. Use the same private SQLite database and [mechanism approval process](Causal-Learning.md). Earlier modes retain their behavior. A database with no approved records still gets the new validator, with no learned guidance. No model weights are changed.

## Decision path

1. Read up to 128 approved records and exclude stale or unauthorized evidence. Embed the source, target and eligible principles plus their triggers locally with all-minilm:22m. Check record visibility again after inference. Changed approvals stop the run.
2. Score each record by 0.82 times source cosine similarity plus 0.18 times recipient similarity and a 0.10 bonus for an exact trigger. Require 0.32 and a margin of 0.04 above the runner-up. An ambiguous result supplies no learned guidance. Scores are ranking heuristics, not confidence probabilities.
3. Ask Qwen2.5 1.5B for the intervention, proposed experiment and metric as before. Preserve direction, contradiction, source-object, existing-practice, permission and novelty checks. Screen for actor reversal and evidence that the recipient actually has an unmet need.
4. Only weak action and outcome links or circular measurements get a second semantic check. Compare action, question, target, metric and available principle. For a missing action or outcome link, a separate recovery path can extract the intervention before a benefit verb if the question independently grounds the change and outcome. Exact and prior-proposal duplicate checks still follow.

All calls consume the worker's execution budget. Retrieval reserves 512 tokens per item plus room for generation. Under the default 16,384-token cap a fresh run can rank at most 26 records in one pass. Larger sets, insufficient run capacity or a source or target over 480 UTF-8 bytes fall back to literal triggers. A semantic recheck may be skipped for lack of room. Daily, deadline and cancellation limits still apply. Vectors are computed on demand. This mode recomputes embeddings. The newer [optional cache](Adaptive-Memory.md) persists approved mechanism vectors. The extra calls have a cost. On the second panel the full new run used 38 calls and 6,399 reported tokens compared with 15 calls and 3,133 tokens for A.

## Paired results

One generation per eligible pair per retrieval method, temperature 0 and seed 42. C, D and E reuse the corresponding saved draft to isolate validator effects. F repeats E with new live generation. Each panel has one explicit prohibition excluded before inference. The primary panel tested 24 cases. E was designed after its review, so the 16 new replication cases are the more informative test of E.

| Arm | Retrieval and validator | Useful / 24 | Useful / 16 | Unsupported / 16 | Useful drafts rejected / 16 cases |
|---|---|---:|---:|---:|---:|
| A | Literal, original | 3 | 1 | 1 | 6 |
| B | Semantic, original | 4 | 1 | 1 | 6 |
| C | Literal, semantic recheck | 4 | 1 | 1 | 6 |
| D | Semantic, semantic recheck | 6 | 4 | 1 | 3 |
| E | D plus role checks and action recovery | 8 | 7 | 0 | 0 |

The original four-way test gave six useful questions for D versus three for A, paired two-sided p = 0.375. On replication E retained seven useful questions, one partial and no unsupported ones. A retained one useful, two partial and one unsupported. E versus B gained six useful outputs without losing any on identical drafts (unadjusted paired p = 0.03125). E versus D gained three (p = 0.25). Multiple exploratory comparisons, a small authored panel and a single reviewer preclude a general superiority claim. The reviewer saw shuffled question text without arm names. Metric and action fields were not independently graded. The independent generation check F matched the emitted questions and all decisions, with different wording for one withheld draft. F is excluded from totals.

The new retrieval correctly selected 12/12 intended records in panel one and 10/10 in replication versus 4/12 and 2/10 for literal triggers. It also supplied a wrong mechanism in one of six cases meant to have no matching record. Retrieval alone did not raise useful yield on replication. In the first panel E withheld a valid independent-review intervention because the action field mentioned self-review. It also allowed a weak route-planning analogy through. The rules are English-language heuristics and do not establish causal effects.

Across 40 unique pairs, E retained 15 useful, two partial and one unsupported question. It withheld 22, including all 12 controls. A retained four useful, two partial and four unsupported and withheld 30. E rejected two of the 17 semantic drafts rated useful. B rejected 12 of those same 17. All trial runs including replays and F used 275 calls and 44,738 reported tokens with no logged errors.

## Reproduce

Run python -B -m unittest and python -B retrieval_review.py from the project root. Add --repeat to the review command for the second panel. [Protocol](Retrieval-Protocol.md) · [Initial sheet](retrieval-review.csv) · [Replication sheet](retrieval-repeat-review.csv)

For fresh local runs use a scratch copy with Ollama running as described in [local setup](Local-Evaluation.md). Move the retrieval-*.jsonl logs, retrieval ratings JSON and review CSV files aside. Keep the earlier discovery data for the approved fixtures. Run python -B retrieval_trial.py A B C D E and python -B retrieval_trial.py --repeat A B C D E F. Use the review commands to generate masked sheets. Save separate JSON mappings of review keys to integer grades in docs/retrieval-ratings.json and docs/retrieval-repeat-ratings.json. Never reuse ratings when drafts change. The logs resume by ID and the review script rejects mismatched replays.
