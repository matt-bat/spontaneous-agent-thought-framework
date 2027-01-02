# Autonomous origins and long-term duplicate suppression

The experimental `--autonomous-learn` service option adds origin selection and application history to [the guarded explorer](Explorer.md). It uses the existing private agent database. Explicit focus takes priority. No scheduler is started by this flag alone, and the previous defaults remain unchanged.

## Results on unseen scenarios

Each arm ran 320 scheduled opportunities without a supplied origin. This was a 20-day simulation on one graph. The model proposed questions for review. A strong question is a concrete testable transfer, not evidence that the proposed causal effect is true.

| Arm | Routed | Inbox | Strong | Partial | Unsupported | Distinct strong | Repeat pairs | Reported tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A previous context explorer | 262 | 21 | 7 | 9 | 5 | 7 | 1 | 89,461 |
| B autonomous origins | 320 | 94 | 41 | 34 | 19 | 14 | 63 | 239,650 |
| C B with frozen direction checks | 320 | 94 | 42 | 35 | 17 | 14 | 64 | 234,075 |
| D C with application history | 320 | 31 | 14 | 11 | 6 | 14 | 0 | 129,423 |

The new selector eliminated 58 starts without a valid path. A attempted 94 directed pairs, largely in reverse. B through D attempted 53, with 309 of 320 starts in the intended technique-to-problem direction versus 50 of 320 for A. The new policy favors usable interventions over raw directed coverage. It can underexplore memories that lack explicit causal language.

D retained all 14 distinct strong transfers seen in C by count, eliminated repeated pair deliveries and used 44.7% fewer reported tokens than C. It still used 44.7% more than A and delivered six unsupported questions versus five for A. The long-term filter fired 139 times, including repeats that existing short-term filters could also catch. The difference in inbox size was 63. This study does not establish that every suppressed reformulation would have been unhelpful.

| First strong deliveries | Days 1–5 | 6–10 | 11–15 | 16–20 |
|---|---:|---:|---:|---:|
| A | 2 | 2 | 1 | 2 |
| B, C, D each | 12 | 0 | 2 | 0 |

Discovery was front-loaded on the static graph. A good transfer asked whether moving cleaning supplies closer would shorten cleaners' walking distances. One failure proposed masking contest officials instead of hiding poets' identities. The next useful test would introduce new evidence over time and measure recovery from saturation.

## Independent scenario validation of the revised checks

The prior resource-flow and identity-role checks were frozen before this run. The trial used new recipient problems and no training on these ratings. B and C attempted the same pair on every slot. Unsupported deliveries fell from 19 to 17, including repeats. At the unique-draft level the added filter caught only one of seven unsupported B deliveries and blocked none of its 14 strong or ten partial drafts. Later inbox decisions can differ because past deliveries affect novelty. The live direction gate fired eight times for resource flow and never for identity masking. The earlier perfect replay result did not generalize.

A separate [24-case contrast panel](direction-holdout.csv) explicitly tested both correct and inverted interventions. The checks caught eight of 12 errors and allowed 11 of 12 valid questions. They missed variants such as binning reusable material and concealing scorer identities. They also rejected a valid question about reducing the need to discard material. This is scenario-level independence. The assistant authored the cases and scored the questions, with no independent human assessor or second model.

## How it works

- At a free start, exclude empty observations, isolated nodes, nonpositive links and disallowed singleton or directed paths. Prefer technique cues in English, unseen eligible routes and origins with a likely recipient need. Weight by recall and a decaying visit count. If there is no technique cue, use the connected pool. Ordinary wave and guard checks still determine whether the chosen path can proceed.
- After causal screening, compare the proposed action family and normalized target text against up to 4,096 most recent stored proposals. Match shared source and question families first. Unknown actions require a literal normalized question match. The same action in a different target remains eligible. Paraphrased target descriptions can escape matching, and coarse action families may collapse distinct variants.
- History derives from existing inbox rows, including dismissed ideas. No new proposal archive is created. Recheck access, evidence fingerprints and parent approvals each time. Deleted or stale proposals stop participating. A 90-day restart test covers paraphrased actions after the seven-day recent history expires. Historical lookups precede expensive novelty comparison but still follow generation.

## Protocol and reproduction

The graph contained 13 starting techniques, 52 possible recipient problems including neutral controls, and 16 isolated observations from eight earlier approvals. Each arm reopened its isolated SQLite database daily and used identical seeds, no manual focus, no new feedback, one cycle, controlled propagation and 16 scheduled slots a day. Limits were 90 seconds, 24 inference calls, 90,000 reserved tokens per attempt and 1.6 million daily. Twenty simulated days are not twenty elapsed days.

Local Ollama used qwen2.5:1.5b and all-minilm:22m. The harness memoized identical model requests across arms and days, yielding 103 fresh Qwen generations across 1,280 opportunities. Reported tokens include logical replays. There is no latency claim or assumption of 1,280 independent generations.

The assistant scored 33 distinct source, target and question triples covering deliveries and additional direction or history rejections, with arm labels omitted from the worksheet. Some examples were seen in debugging. Grade 2 requires a plausible specific intervention with a measurable target benefit. Grade 1 marks partial transfer or unclear measurement. Grade 0 marks unsupported or reversed proposals. Distinct strong counts use the first strong delivery per directed pair. Repeat pairs count subsequent deliveries for any previously delivered pair regardless of grade.

Run the first command to check the archived results. Use an unused directory for live replication. The first review there creates a blank sheet. Fill grades and reasons and repeat the review. The contrast script regenerates its CSV.

```sh
python origin_review.py docs
python origin_trial.py results
python origin_review.py results
python direction_holdout.py
python -m unittest
```

[Trial log](origins.jsonl) · [Scored examples](origins-review.csv) · [Contrast tests](direction-holdout.csv)
