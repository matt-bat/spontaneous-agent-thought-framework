# Open-ended mechanism discovery · v0.5.0 development

Use --discover on the service to try the stricter research profile D. It can be combined with --wave controlled. It replaces the other evaluation flags for the run. The default is unchanged. See [host setup](Host-Integration.md) and [Ollama models](Local-Evaluation.md).

## What the evaluator discovers

Given an ordered pair, Qwen2.5 1.5B proposes a principle in its own vocabulary, a question about a recipient-side experiment and a metric. The principle goes into the decision note, the question into the candidate and the metric into the uncertainty field. The host reviews the idea. A single proposal never creates a permanent rule.

The evaluator checks explicit negation, response shape, exact duplication and semantic similarity against prior proposals and uncited facts. The final screen checks for an apparent direction of transfer, overlap between the principle, action and recipient terms, and evidence of an intervention beyond a restatement. Four-character word roots are heuristic evidence. They cannot establish causal validity. The framework retains the existing execution budgets and path checks. No new model or external service is required.

## What changed in actual questions

Two fresh panels of 22 directed pairs each contained 14 potential transfers and eight controls. None of the source descriptions matched the existing eight action families. Unfamiliar here means outside the framework's vocabulary. We cannot establish what the model saw during training.

| Treatment across 44 pairs | Useful | Partial | Unsupported | Withheld | Controls emitted |
|---|---:|---:|---:|---:|---:|
| A · Existing prompt and similarity | 6 | 5 | 8 | 25 | 4 |
| B · Existing eight families | 0 | 0 | 0 | 44 | 0 |
| C · Open proposal before final screen | 14 | 7 | 18 | 5 | 11 |
| D · Strict discovery | 9 | 2 | 5 | 28 | 0 |
| E · Flexible discovery | 14 | 7 | 12 | 11 | 5 |

Controls are included in unsupported counts. Withheld includes pre-generation exclusions. B is an intentional coverage check. A/B share one draft and C/D/E another. C keeps format and prior-memory checks. E is a replay filter added after panel one. Its first-panel results are exploratory. Only D is enabled by --discover. E is available as discovery.FlexibleDiscovery for research.

| Panel | A useful | D useful | D wins / losses vs A | Two-sided exact p | D unsupported |
|---|---:|---:|---:|---:|---:|
| Initial | 4 | 3 | 2 / 3 | 1.00 | 4 |
| Replication | 2 | 6 | 5 / 1 | 0.219 | 1 |

The pooled improvement from 6 to 9 useful questions was inconsistent across panels. Both panels used the same D prompt and rules. The replication retained six useful ideas and withheld all controls, including reversed roles. A successful example moved anonymous voting into engineering design reviews. Another adapted adjustable workbenches to musicians' chairs. An important failure occurred when the source required independent review but the model suggested checking one's own work. The lexical check failed to catch the reversal. A semantic check for who performs the intervention should be tested next.

The two panels used 121 local model and embedding calls, 17,598 reported tokens and no recorded inference errors. Each generator skipped one explicitly negated pair per panel. Generation used temperature zero and seed 42. One reviewer graded 84 shuffled drafts with arm names hidden. Style can reveal the generator and the reviewer also authored the fixtures. Independent scoring and a larger sample are needed before promotion. No claim of general superiority is warranted.

## Reproduction

Run python -B -m unittest, python -B discovery_review.py and python -B discovery_review.py --repeat. The [protocol](Discovery-Protocol.md), [first sheet](discovery-review.csv) and [replication sheet](discovery-replication-review.csv) accompany the raw JSONL runs. For fresh generation use a scratch copy. Move discovery-*.jsonl, discovery-*ratings.json and discovery-*review.csv out of docs first. With local Ollama running, execute python -B discovery_trial.py baseline and python -B discovery_trial.py discover, then repeat both with --repeat. The trial resumes by ID. Do not mix runs across changed fixtures or prompts. Run both review commands to generate fresh sheets, score them separately, and save JSON maps of sheet keys to integer grades in docs/discovery-ratings.json and docs/discovery-replication-ratings.json. Rerun the review commands. Prior grades are specific to the recorded questions.
