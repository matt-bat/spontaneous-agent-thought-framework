# Benchmark results

## 0.5.0 development

| Study | Main comparison | Limitation |
|---|---|---|
| [Directed analogies](Semantic-Pilot.md) | The hybrid abstained on all 12 final pairs. | Similarity rejected promising transfers. |
| [Conceptual novelty](Conceptual-Novelty.md) | 10 useful questions versus 7 for similarity across 44 pairs. | The second panel tied on useful yield. |
| [Open discovery](Discovery.md) | 9 useful questions versus 6 for similarity across a separate 44 pairs. | Strict discovery still emitted 5 unsupported questions. |

Use the linked protocols for paired counts, controls and reproduction commands. The studies use synthetic fixtures and single-reviewer judgments.

# 0.4.0-alpha

## Propagation

[Controller trial](Controller.md) · [Raw data](controller-trial.json) · [Energy transport](Parallel-Wave.md) · [Earlier profiles](Wave-Study.md)

Eight starts on each of 224 graphs gave 1,792 paired starts. The following summaries use 1,536 starts across six structured families. The other 32 graphs are random controls. Mass is probability assigned to immediate neighbors in the same synthetic group.

| Arm | Same-group mass | Median selection |
|---|---:|---:|
| One hop | 87.570% | 0.094 ms |
| Two hops | 87.566% | 0.260 ms |
| Two hops with reduced confidence weight | 87.565% | 0.256 ms |
| Four hops | 87.583% | 6.521 ms |
| Controlled | 87.566% | 0.275 ms |

The roughly 24-fold speedup applies only to controlled versus fixed four-hop selection. Layout, inference and service overhead are excluded. Two-hop selection was faster than controlled. Separate warmed CPU tests found process parallelism slower at 160 nodes.

## Question quality

[Full protocol and variants](Thought-Quality.md) · [Review labels](quality-ratings.json) · [First batch](quality-live.jsonl) · [Second batch](quality-fresh.jsonl) · [Third batch](quality-check.jsonl) · [Exploratory repeat](quality-structured.jsonl)

Local Qwen2.5 1.5B and all-minilm evaluated 36 distinct directed pairs. A single unblinded reviewer rated emitted questions. The baseline here is the experimental cross-domain prompt used in this study.

| Treatment | Emitted | Useful | Partial | Unsupported |
|---|---:|---:|---:|---:|
| Baseline | 18 | 1 | 3 | 14 |
| Relationship validation | 2 | 1 | 1 | 0 |
| Validation plus confidence threshold | 0 | 0 | 0 | 0 |

Validation preserved useful yield at 1/36. Draft confidence had a worse Brier score than a constant estimate (0.0725 versus 0.0601, lower is better). Revision prompts changed between batches. The anchored revision produced one useful question in ten cases. No overall revision advantage has been established.

## Reproduce from the repository root

~~~sh
python -B -m unittest
python -B controller_trial.py
python -B quality_review.py
~~~

The latter commands summarize saved evidence. For fresh timings move docs/controller-trial.json aside in a scratch checkout. For live inference follow the [local setup](Local-Evaluation.md) and [trial instructions](Thought-Quality.md). Review new outputs before attaching labels. Timings are machine-dependent.
