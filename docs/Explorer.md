# Adaptive exploration and contextual confidence

The new service option `--explore-learn` enables GuardedExplorer. Existing flags and defaults remain unchanged. This is an experimental local capability. Use a private agent database with the same local Ollama setup and reviewer-approved mechanisms as [cached retrieval](Adaptive-Memory.md).

## Decision summary

The baseline reached 26 of 60 possible source and target pairs. All exploration variants reached 60. Fixed rotation produced the most distinct strong transfers. Adaptive exploration reduced the gap to one and its fully weighted version used 8.9% fewer reported tokens than fixed rotation. Context weighting changed choices without a demonstrated quality advantage. Leave deployment opt-in.

| Arm, 150 scheduled attempts each | Pairs | Inbox | Strong | Partial | Unsupported | Distinct strong | Repeated pairs in inbox | Reported tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A cached semantic baseline | 26 | 18 | 13 | 3 | 2 | 8 | 6 | 73,087 |
| B previous fixed rotation with global confidence | 60 | 33 | 20 | 7 | 6 | 14 | 10 | 106,706 |
| C adaptive exploration | 60 | 37 | 22 | 9 | 6 | 13 | 13 | 112,596 |
| D C plus causal checks | 60 | 32 | 20 | 7 | 5 | 13 | 10 | 97,273 |
| E D plus global confidence | 60 | 33 | 20 | 8 | 5 | 13 | 11 | 94,805 |
| F D plus contextual confidence | 60 | 32 | 20 | 7 | 5 | 13 | 10 | 97,251 |

### First strong deliveries by simulated day

| Arm | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 5 | 0 | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| B | 6 | 2 | 1 | 2 | 0 | 1 | 0 | 2 | 0 | 0 |
| C through F, each | 4 | 4 | 1 | 2 | 0 | 1 | 0 | 1 | 0 | 0 |

F increased distinct strong deliveries 62.5% over A. Its strong share fell from 72.2% to 62.5%, and unsupported deliveries rose from two to five. In C versus D, validation reduced unsupported deliveries by one and retained the distinct strong count. The two runs shared 149 of 150 selected pairs. D and F had identical inbox decisions despite six mechanism selection changes on the same 150 pairs. E and F differed on six selections and three inbox decisions. F used nonneutral confidence on 74 attempts compared with 105 for E. The simulated feedback was overwhelmingly positive or duplicate, with only one dismissal for F. These outcomes provide limited evidence about learning from rejection. No arm delivered a first strong idea in the final two days.

### Direction checks after analysis

One helpful question proposed placing a wrench near a workbench and measuring the walking distance saved. Failure cases recommended discarding scraps to encourage reuse or hiding reviewers instead of authors. The shipped GuardedExplorer adds resource-flow and identity-role checks to F. Applying those checks to F's frozen inbox removed five unsupported deliveries across three recurring errors and retained all 20 strong and seven partial deliveries. This is an in-sample filter replay. It does not rerun feedback, routing or generation. The delivered option needs independent replication. The separate beneficiary check added during testing was verified against every D, E and F draft by the summary script without a decision or rejection-reason change.

## How it works

- The worker chooses an origin as before. At each hop the explorer prefers unseen authorized destinations with positive wave mass. After initial coverage it uses the square root of wave weight divided by the square of one plus the effective attempt count. Attempts age with a seven-day half-life since last visit. Recent useful, dismissed and duplicate ratings multiply the weight by 0.70, 0.25 and 0.12 respectively, discouraging repetition. Unrated routes keep full weight.
- Completed attempts, including abstentions, save a directed evidence fingerprint, capped count and timestamp atomically with worker results. Each agent retains up to 4,096 route records. Failed transactions roll back. Evidence changes yield a new key. Treat even hashed local history as sensitive.
- Validation checks for copied actors, missing recipients, copied beneficiaries, unsupported effects and questions about applying an analogy. Existing semantic, direction, permission and novelty checks remain active. These are English-language heuristics for candidate experiments. They cannot verify that an intervention actually works.
- Context confidence uses the same reversible, time-decayed reviewed outcomes as global confidence. The target need determines relevance through overlap of eight heuristic categories such as accuracy, bias, reminders and waiting. Outside those categories a fallback requires at least two shared content stems. Disjoint known categories contribute zero. Relevance scales evidence before smoothing, and the semantic floor remains in force. Categories are hand-authored and can miss paraphrases.

## Evaluation limits and reproduction

A seeded agenda shuffled 15 source topics daily with four fresh recipients each, including mixed mechanisms and neutral controls. Each agent had its own temporary SQLite database reopened daily, with eight identical curated approvals. The worker selected the recipient via controlled propagation and generated a single-cycle proposal. Limits were 24 calls, 96,000 reserved tokens per attempt, 1.6 million per simulated day and a 90-second deadline. Slots were 4,000 simulated seconds apart. Synthetic feedback rewarded an intervention cue plus a shared recipient word of at least five letters and marked repeated deliveries on the same pair as duplicates.

The additional free-origin test used six new sources, twelve targets, the isolated historical evidence nodes and no assigned focus or new ratings. Across 32 slots per arm A, C and F each routed 18 times, reached 15 directed pairs and delivered four strong and one partial question. Fourteen starts per arm found no safe path. This checks whole-worker behavior on a small graph. Improvements from agenda-driven coverage did not carry over here. An interrupted first run was discarded and the full test restarted.

Local Ollama ran qwen2.5:1.5b and all-minilm:22m. The completed trials comprised 900 agenda-driven attempts and 96 free-origin attempts with 69 and 15 fresh Qwen calls respectively. Identical requests were replayed within each experiment. Primary agenda retrieval embeddings were live. Token counts reflect logical per-arm requests including replays. These are paired simulations with a single seed sequence and shared generations. Counts cannot be treated as independent samples, production latency, or ten real days of operation.

The assistant graded distinct source, recipient and question triples with arm names omitted, independently of simulated feedback. Some examples were seen during debugging. Grade 2 requires a plausible specific transfer with an observable target benefit, grade 1 indicates partial transfer or unclear measurement, and grade 0 indicates unsupported, reversed or incomplete suggestions. Distinct strong counts use first delivery per directed pair. They measure useful applications, not original scientific discoveries. There was no independent human review.

Run from the project root. The first two commands verify archived results. Use a fresh directory for live generation. The first review pass on new data creates worksheets for manual grading. Run it again after filling the grades and reasons.

```sh
python explorer_review.py docs
python explorer_review.py docs --free
python explorer_trial.py results
python free_trial.py results
python explorer_review.py results
python explorer_review.py results --free
```

[Agenda log](explorer.jsonl) · [Agenda review](explorer-review.csv) · [Free-origin log](free.jsonl) · [Free-origin review](free-review.csv)

Next, compare fixed rotation and adaptive routing with identical validation and confidence, use multiple graph seeds and independent reviewers, and test selection of connected starting points while preserving access checks. Include held-out cases for the revised direction rules before promoting them.
