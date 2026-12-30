# Live question quality trial

Use --validate-relations for the conservative filter or --refine for experimental draft review and one anchored revision. Both service options are compatible with --wave controlled. Existing defaults remain unchanged.

The relationship filter recognizes seven English intervention families through vocabulary and target symptoms. It checks for signs of a transferable action and target detail, rejects some causal and negated statements and abstains on unknown patterns. It is directional, considers the last adjacent pair on longer paths and can miss paraphrases. It cannot establish entailment. The existing source guard, local novelty comparison and execution budget still apply. Both model passes spend the same call, token and time budgets. Missing drafts can trigger a fresh attempt. Contradictions stop refinement.

## Matching and review

Local Qwen2.5 1.5B at temperature zero, seed 42, produced questions on 36 distinct synthetic pairs including eight unrelated controls. Local all-minilm:22m checked novelty. A is the existing experimental cross-domain evaluator used in the earlier quality study. B filters that same draft for a supported relationship. C adds a confidence threshold. D revises when C does not accept a draft and the fact pair has a supported mechanism. A through C reuse one generation to isolate filtering. D has extra inference cost. These are paired evaluator trials independent of graph selection. The underlying model and prompts are English.

I rated output questions after reading the treatment results. A 2 requires a coherent target-side intervention and measurable outcome. A 1 indicates a partial analogy or a question needing substantive repair. A 0 indicates an unsupported connection or failed transfer. Abstentions and failed responses earn no useful result. This single-reviewer analysis is unblinded. The structured trial includes the framework's assembled wording in its rating.

| Cases | Arm | Emitted | Useful | Partial | Unsupported |
|---|---|---:|---:|---:|---:|
| 36 distinct | A baseline | 18 | 1 | 3 | 14 |
| 36 distinct | B relationship only | 2 | 1 | 1 | 0 |
| 36 distinct | C plus confidence | 0 | 0 | 0 | 0 |
| First 16 | D generic revision | 3 | 1 | 1 | 1 |
| Next 10 | D guided revision | 0 | 0 | 0 | 0 |
| Last 10 | D anchored revision | 1 | 1 | 0 | 0 |
| Same last 10 repeated | D structured action and outcome | 3 | 0 | 2 | 1 |

B improved precision largely by abstaining. Its useful yield stayed at 1/36. The anchored revision produced a useful school dismissal experiment where the baseline abstained. Two malformed responses in that batch count as failures. One earlier interrupted case in the first batch was retried after a validation error. The repeated structured test is exploratory. The D designs changed across batches, so their totals cannot be interpreted as a single treatment or ranked across different prompts. The check batch alone tested the service's --refine strategy. One useful output on ten cases is insufficient evidence of superiority.

## Confidence diagnostic

An empirical two-bin calibrator fitted to 19 previously reviewed outputs estimates usefulness from explicit transfer wording (apply, implement or mitigate stems). Beta(1,1) smoothing gives 3/7 for five cue-positive drafts and 1/16 for the remaining 14. The experimental threshold is 0.4. On the 18 emitted baseline drafts the Brier score was 0.0725 versus 0.0601 for a constant 3/21 estimate. Lower is better. This confidence signal failed to generalize and rejected the useful B draft. It is unsuitable for automatic promotion. Anchored and structured revisions use fixed phrasing, so the cue provides no independent evidence on those revisions and is only used on drafts there.

## Reproduction

Run python -m unittest and python quality_review.py from the repository root. The four JSONL files under docs/quality-* contain paired proposals, nulls, calls and reported tokens. The first three completed batches used 106 model and embedding calls and 18,556 reported tokens combined. The repeated structured test used another 29 calls and 4,457 reported tokens. These totals exclude the interrupted attempt. See quality_trial.py for the paired facts and docs/quality-ratings.json for the review. Run python quality_trial.py in a separate copy with the four result files moved aside to regenerate with local Ollama. The runner skips completed cases. Review regenerated questions independently before reusing any scores. Suggested next evaluation is blinded review on a broader vocabulary with out-of-family mechanisms and explicit targets for useful yield and unsupported-output rate.

