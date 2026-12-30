# Conceptual novelty · v0.5.0 development

Run the service with --conceptual to try the new evaluator, optionally alongside --wave controlled. This evaluator replaces the other evaluation flags for that run. Defaults are unchanged. The result is advisory and uses the two most recent authorized observations in source-to-target order.

## How it works

A draft has to name a recognized technique present in the source, introduce it into a target that does not already mention that technique, and use two distinctive target terms. The detector groups English expressions into eight families covering verification, offset timing, grouping, alternation, capacity reservation, pilots, redundancy and visual coding. It compares short word stems for the target context. A prior application of the same technique with two overlapping target stems vetoes the draft.

Only after those checks can a draft bypass similarity to its two cited observations. Exact repeats remain blocked. Previously proposed questions and uncited memories keep their existing lexical and embedding checks, including uncertainty handling. Permission checks and inference reservations remain active. This bounded heuristic can mistake ambiguous words for actions. It does not infer arbitrary new mechanisms, prove benefit, or check whether a proposal is new outside the available memory.

## Live paired results

The local Qwen2.5 1.5B model generated one shared draft per eligible pair at temperature zero and seed 42. All-minilm:22m performed embedding comparisons. All screens used the same prompt, target-word gate, synthetic inputs and generated questions. A is the existing similarity screen. B is the earlier experimental action-word exception. C is conceptual novelty. These are screening comparisons, not full pipeline or generation model comparisons.

| Panel | Screen | Useful | Partial | Unsupported | Withheld |
|---|---|---:|---:|---:|---:|
| 28 fresh pairs | A | 3 | 1 | 5 | 19 |
| | B | 4 | 1 | 5 | 18 |
| | C | 6 | 2 | 0 | 20 |
| 16 further pairs | A | 4 | 2 | 2 | 8 |
| | B | 4 | 2 | 2 | 8 |
| | C | 4 | 0 | 0 | 12 |

The primary useful-yield comparison on the initial panel was 3 wins and 0 losses for C versus A (two-sided exact sign test p = 0.25). C versus B was 2 wins and 0 losses (p = 0.50). The replication was added after seeing panel one. It used the unchanged prompt, filters and rubric, eight familiar transfers, four beyond the vocabulary and four controls. It gave one win and one loss versus each baseline (p = 1). Across both panels C emitted 12 questions, including 10 rated useful. C emitted none of the 16 controls. A and B each emitted two controls. There were 110 recorded calls and 10,130 reported tokens across the shared trial, with 42 drafts, two pre-generation negation exclusions and no recorded errors.

### Why a decision changed

The model asked “Would using a checklist reduce the likelihood of forgetting batteries when packing camera bags?” The similarity score was 0.7505, over the 0.74 cutoff. The checklist came from sailors, and the new target was a photographer's packing process. C retained that application. In the second panel, C missed an alignment-guide experiment for dressmakers because it lacked that action family. A recognized name can also mask an incomplete transfer. The question about a campsite reservation system did not adequately explain how reserving capacity would help late arrivals.

A single reviewer rated shuffled questions with arm decisions hidden. The same reviewer wrote the fixtures and could infer some treatments. The first panel favors the known vocabulary. No independent review or statistical superiority has been established. The next comparison should withhold entire technique families, use independent reviewers, and compare candidate recall at matched unsupported-output rates.

## Reproduce

Use Python 3.12 at the project root. Run python -B -m unittest, python -B concept_review.py and python -B concept_review.py --replicate for the saved runs. See [protocol](Concept-Protocol.md), [initial ratings sheet](concept-review.csv) and [replication sheet](concept-replication.csv).

For fresh inference follow [local setup](Local-Evaluation.md). In a separate scratch checkout move the two concept JSONL logs, the concept ratings JSON files and CSVs aside. Run python -B concept_trial.py and repeat with --replicate. Run both review commands to produce fresh shuffled sheets. Save separate JSON mappings from string review keys to integer grades 0, 1 or 2 and repeat the review commands. Do not apply earlier grades to new drafts. Do not mix logs after changing cases or prompts.
