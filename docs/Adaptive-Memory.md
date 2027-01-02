# Persistent mechanism retrieval and eight simulated days of discovery

## Service configuration

Use one evaluator flag on the existing thought service command. No default changed.

- `--semantic-learn` recomputes the full eligible set each time.
- `--cached-learn` reuses MiniLM embeddings for approved principles and their normalized triggers. This is the preferred option from this trial.
- `--adaptive-learn` also incorporates reviewed use of a mechanism into ranking. Keep this experimental.

Each agent's existing SQLite file acquires a mechanism_vectors table on open. Treat this file and backups as sensitive. A vector is keyed by approval ID, text hash and the resolved local all-minilm:22m digest with a format version. The cache excludes source and target observations, generated questions, and novelty comparisons. Those items may still exist in the ordinary graph or inbox. Deleting an approval deletes its vector. Changed access or evidence blocks reuse even if a row remains on disk. Model changes invalidate old vectors on lookup. An unavailable digest disables reuse and writes. A changed digest during inference stops the attempt. Malformed vectors are recomputed and incompatible dimensions are evicted for retry.

When a complete ranking exceeds the remaining run budget, the new modes can warm a subset and use literal matching for that turn. They never rank a partial set. Warming reserves at most half the remaining token allowance and leaves at least 2,048 tokens. Large novelty comparisons can still exhaust a run. The default cap is 16,384 tokens. The larger simulation budget below is explicit. Version checks use the local Ollama tags endpoint and elapsed deadline, outside the model inference counter.

## What confidence means

A reviewed useful child contributes positive evidence. Dismissals and duplicates contribute negative evidence. Unrated proposals have zero weight. Recompute from the last 1,024 rated uses, checking current evidence access and fingerprints. Discount each contribution by half every 30 days since proposal creation. The score is (2 + positive weight) / (4 + positive weight + negative weight). This is a smoothed preference estimate. It cannot establish causal truth. Reversing feedback changes the next ranking.

For a base score of at least 0.32, add 0.36 times the difference between confidence and 0.5. The base combines source similarity (82%), target similarity (18%) and a 0.10 exact trigger bonus. The adjusted winner must still reach 0.32 and lead by 0.04. A card below the original floor cannot be promoted. No autonomous proposal approves itself.

## Trial design

The local CPU Ollama runtime used qwen2.5:1.5b and all-minilm:22m. Each arm reopened an isolated SQLite state every simulated day. All began with eight previously curated approvals. A seeded scheduler shuffled 12 fixed origins each day. Controlled propagation selected a recipient from four links per origin. One origin provided neutral controls. The worker ran a single cycle with scheduled claims, 4,000 simulated seconds between slots, a 90-second real deadline, 20 calls, 65,536 reserved tokens per attempt and a daily cap of 1,000,000. The explicit origins test autonomous recipient selection and proposal generation within a supplied agenda. These are synthetic sessions, not eight days of unattended deployment.

A, B and C used the service modes in the order above. D was added after inspecting saturation. It uses C with a trial-only scheduler that withholds already visited destinations for each origin until a four-day rotation finishes. All observations remain available to novelty checks. D is exploratory and has no separate unweighted rotation control.

Feedback followed a fixed simulated policy. Repeated accepted pairs received duplicate feedback. Otherwise a matching intervention cue and at least one shared target word of five letters or more earned useful feedback. Remaining cases were dismissed. The policy can reward poor suggestions. Quality grades were assigned separately by the assistant using unique source, target and question text with method columns omitted. Some run examples were inspected during debugging. This is a single reviewer, with no independent human ratings. Grade 2 requires a plausible specific transfer and observable target benefit, 1 indicates partial transfer or unclear outcome, and 0 means unsupported, unrelated or empty. Count a strong discovery once per distinct source and target, on its first grade-2 inbox delivery. A repeated strong question does not count again.

The harness shared byte-equivalent model requests by sorted JSON key within each experiment. Primary retrieval embeddings ran live per arm. Generation and other matching inference requests could replay, including across days. Token counts are logical per-arm model reports including replays. They do not measure wall time, cost billed or independent generations. Results are paired descriptive comparisons on one seed.

## Primary comparison

| Per 96 opportunities | A semantic | B cached | C weighted |
|---|---:|---:|---:|
| Distinct pairs reached out of 48 | 24 | 24 | 24 |
| Inbox deliveries | 14 | 14 | 14 |
| Strong / partial / unsupported | 10 / 4 / 0 | 10 / 4 / 0 | 10 / 4 / 0 |
| First strong discoveries | 9 | 9 | 9 |
| Total embedding inputs | 3,901 | 3,141 | 3,141 |
| Reported tokens | 72,713 | 59,793 | 59,793 |
| Reserved tokens | 2,193,920 | 1,804,800 | 1,804,800 |

Both caches served 760 of 768 card lookups (99.0%). The first cold batch filled all eight entries. Total embedding inputs fell 19.5% and reported tokens fell 17.8%. Pair selection, mechanism, draft, decision and abstention reason matched on every paired attempt. C used non-neutral confidence 55 times. No winner changed. A/B/C together required 24 fresh Qwen generations. Only one of nine distinct strong deliveries in each arm occurred without a selected card. This is evidence of useful transfer within a small graph, with limited evidence of genuinely new mechanisms.

The agents delivered five new strong ideas on day one, one per day on days two through five and zero thereafter. Three deliveries on day eight included no new strong ideas. The finite recent history allowed old suggestions to resurface. Of 82 abstentions per arm, 37 were exact matches and 14 had uncertain similarity. Repeated strong drafts withheld by duplicate filtering are not necessarily missed discoveries.


## Follow-up on saturation

D visited all 48 pairs, made 48 fresh Qwen calls and used 71,953 reported tokens over 96 slots. The higher cost than C comes with more opportunities that progress to novelty checks. It delivered 29 questions, of which 19 were strong, eight partial and two unsupported. The strong share of the inbox fell from 71.4% to 65.5%. D produced 16 first strong discoveries compared with nine for C, a 77.8% increase in count on this graph. D was added post hoc, so this difference cannot establish that weighting helped.

| Simulated day | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A, B or C deliveries | 7 | 1 | 1 | 1 | 1 | 0 | 0 | 3 |
| A, B or C new strong | 5 | 1 | 1 | 1 | 1 | 0 | 0 | 0 |
| D deliveries | 8 | 5 | 4 | 3 | 3 | 3 | 3 | 0 |
| D new strong | 5 | 4 | 3 | 2 | 0 | 1 | 1 | 0 |

One strong transfer asked whether adjustable counter height could reduce baristas' reported discomfort. An unsupported answer asked roasters to sell subscriptions to stabilize illustrators' income. Another kept the source performers and their music stands when the target was sculptors at benches. The next validator experiment should explicitly check that the proposed actor and intervention belong in the target setting.

## Mixed-cue challenge

Twelve additional problems combined cues from competing mechanisms. Each comparison replayed C's recorded day-eight history in a fresh database and presented one fixed pair to B and C. The challenge used 13 fresh generations across 24 attempts, sharing identical inputs within each pair. One pair was screened out before generation. Weighting changed two selections (zero-based cases 3 and 8). Both strong drafts became partial. A permission reminder shifted to online registration. An advance registration idea became a check at an already crowded counter. B produced four strong drafts and delivered one. C produced two strong drafts and delivered none. Each delivered two unsupported questions. Small samples, overlapping history and simulated ratings limit generalization.

**Recommendation.** Enable caching alone for this workload. Keep confidence weighting opt-in until a held-out trial tests target-specific feedback, especially negative judgments. Evaluate rotation with both selectors across fresh graphs and multiple random seeds. Require better actor and outcome checks before deploying rotation. Across all completed runs there were 408 worker attempts and 85 fresh Qwen generations, with identical requests reused as described above. No latency improvement was measured.

## Reproduction

With both models available on local Ollama, run from the project root using an unused results directory. The logs use exclusive creation. The review command generates a blank sheet on first run. Fill the grades and rationales before repeating it. Running the last command against docs verifies the supplied review and prints the original metrics.

```sh
python longitudinal.py results
python longitudinal.py results --explore
python selection_challenge.py results
python longitudinal_review.py results
python longitudinal_review.py docs
```

See [paired runs](longitudinal.jsonl), [rotation](exploration.jsonl), [challenge](challenge.jsonl) and [scored examples](longitudinal-review.csv). The incremental cold-start fix for larger inventories was tested separately. It does not activate with eight cards and this trial budget.
