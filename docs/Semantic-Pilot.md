# v0.5.0 development · Directed analogy pilot

Built from v0.4.0-alpha. The service accepts --semantic alongside --wave controlled. Keep --semantic separate from --refine and --validate-relations. All remain opt-in. The new mode looks at the most recent ordered pair. It expects an explicit remedy and an unresolved recipient problem in English, then tries the previous rule evaluator. After an abstention it asks the local model for a general strategy, a question about the recipient and a metric. The fallback requires two distinctive target terms, a novel question and no explicit negation. The earlier rule route retains its own evidence checks. Permission checks run before and after each inference on a traversal. Contradictions stop fallback.

This is a heuristic. Word matches cannot prove entailment, and the directional vocabulary misses valid paraphrases. A model-generated note or metric can be wrong even when a question sounds plausible. Keep the inbox advisory. No confidence estimate or automatic promotion is enabled.

## Protocol

Qwen2.5 1.5B, temperature 0, seed 42, with all-minilm:22m for novelty. Runs use synthetic isolated pairs, no prior candidates, one graph consideration and a shared ceiling of four calls, 8,192 reserved tokens and 90 seconds per case. Inputs are matched across arms. Runs are sequential in fixed shuffled order. They measure evaluator behavior, excluding traversal and scheduling. Outcomes share drafts for filter comparisons. Review used shuffled unique questions and the [rubric](Semantic-Rubric.md). The implementer rated them with arm names concealed, but could infer some treatments from style and had previously seen a few outputs. No independent review has occurred.

## Development findings

- On panel 1 (16 pairs), the original experimental prompt produced two useful and four unsupported questions. Its rules retained one useful and zero unsupported. The new mechanism prompt produced two useful and two unsupported. A second model audit requiring quoted spans rejected both useful outputs and accepted only one partial question.
- On panel 2 (16 new pairs), the two-stage abstraction experiment produced one unsupported library analogy for a shelter problem. Exact quote checks rejected 14 attempts and a negation check excluded one. The original prompt and rules each produced zero useful results.
- An exploratory repeat used a simpler strategy prompt with a target-term check. It retained one useful question on each panel. It still emitted four unsupported questions on panel 2. Reusing these cases makes this diagnostic evidence only.

## Reproduction

Run python -B -m unittest and python -B semantic_final.py. Use python -B semantic_review.py for the first panel, --holdout for the second, and add --repeat to either for the exploratory comparison. A/B in the printed pilot summaries are the original draft and its old relationship filter. C/D are each experimental proposal before and after its last gate.

To regenerate, use a scratch copy with Ollama running and the [two local models](Local-Evaluation.md) installed. Move the semantic-*.jsonl logs, ratings and review CSV to a separate folder first. Run python -B semantic_trial.py CODE once per code. A and C cover the first panel, R and E the second, G and F the repeats, and J and K the final baseline and hybrid. Each log resumes by case ID. Use fresh logs after any fixture or prompt change. Without ratings the review scripts display questions for scoring. The final script writes the [review CSV](semantic-blind.csv). Enter scores in a separate copy and store the ID-to-grade mapping as docs/semantic-final-ratings.json. Never reuse old labels for changed questions.


## Final comparison on 12 new cases

| Treatment | Useful | Partial | Unsupported | Absent |
|---|---:|---:|---:|---:|
| Original cross-domain draft | 0 | 1 | 7 | 4 |
| Existing relationship filter | 0 | 0 | 0 | 12 |
| Hybrid | 0 | 0 | 0 | 12 |

No useful-yield gain was demonstrated. The original and filter shared 22 calls and 3,503 reported tokens. The hybrid used 31 calls and 4,124 tokens. No model errors were recorded in this panel. Four cases failed direction checks before inference. Seven stopped on source similarity and one lacked distinctive target evidence. There were no discordant useful outcomes for a paired test. This is not evidence of equivalence.

The v0.5.0 milestone remains open. Next steps include independent scoring, testing separate source and prior-proposal similarity policies on a new panel, and evaluating controls with less obvious wording. The current samples cannot support a confidence recalibration or a production change.

## Exploratory duplicate diagnostic

Run semantic_trial.py L for a synthetic-only replay of the fallback with source similarity recorded rather than enforced, and M for the experimental evidence exception. The replay found that a question about using checklists for nursing carts scored 0.822 against source material. Most other high-similarity drafts lacked a new intervention. The M policy tests for shared words from the action before the source purpose clause and requires target evidence plus experiment wording. For qualifying proposals it excludes both cited facts from the similarity comparison, retaining prior proposal text and other memories. This heuristic can misidentify ordinary nouns as actions. It is available through semantic.EvidenceEvaluator for experiments only.

M produced one useful question on the same twelve pairs, with eleven abstentions and no observed unsupported output. It asked “How effective is a checklist system in preventing nurses from forgetting supplies when preparing treatment carts?” The reviewer saw this example before designing M. This is a regression example, not a fresh test of effectiveness. Keep the existing service novelty behavior until independent data supports changing it.
