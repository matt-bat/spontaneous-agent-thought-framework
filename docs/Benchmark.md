# How often did the thought layer produce a useful connection?

**This pilot found no quality advantage for 3D traversal.** The experiment used six synthetic observations, twelve undirected links and one step per attempt. It tested how the engine chooses a second memory and how a small local model phrases an analogy. It did not test long chains, independent human ratings or a production memory graph.

## Corrected comparison

Each of 24 ordered pairs was evaluated once on the local machine using Ollama 0.40.26, Qwen2.5 1.5B (65ec06548149) and MiniLM 22M (1b226e2802db). We reused the same response for every method that picked that pair, isolating differences in selection. We used the experimental prompt and the normal grounding, evidence and novelty checks. We also scored each accepted question against a separate rubric below.

| Selection method | Expected gate pass | Expected strict pass | Simulated gate passes per 600 |
|---|---:|---:|---:|
| Uniform among linked neighbors | 79.2% | 4.2% | 477 |
| Weighted, distance removed | 78.9% | 4.0% | 470 |
| 3D wave | 78.9% | 4.1% | 471 |

For each origin the expected rate sums selection probabilities over qualifying neighbors. The table averages those rates over the six origins equally. The last column separately simulates seeds 0–99 for each origin. **These are 600 matched draws, not 600 fresh model answers.** All three methods picked the same destination in 532 draws. The wave and weighted methods differed in only 14. The small graph and similar distances gave spatial weighting little opportunity to change the result.

**19 of 24** passed the automated gates. Three failed the word-overlap check and two resembled the supplied source facts too closely. Eleven of the 19 repeated the question verbatim in the uncertainty field. These counts show why automated acceptance alone is a poor proxy for usefulness.

### Review of actual questions

I scored the accepted questions as a single AI reviewer after generation. This was an exploratory, unblinded review. There was no human panel. The strict screen requires 2 on both dimensions. A failed generation contributes zero to the per-attempt rate and has no review score.

| Score | Mechanism | Testability |
|---|---|---|
| 0 | Invents a causal link or reverses the premise | No actionable comparison or sensible response variable |
| 1 | Plausible analogy with an implicit mapping | Identifies only a change or only a measurable outcome |
| 2 | Explicitly transfers a technique to a compatible setting | Names a change and an observable outcome in that setting |

Only the **clinic → kiln** question passed both dimensions. It proposed reserving capacity to reduce peak demand. A first experiment could compare peak load under a reserved-capacity schedule and a fixed schedule with the same jobs. The idea still requires validation.

The **library → server** question attributed a library queue to server crashes without evidence that those systems were connected. The **train → library** question proposed changing the train timetable to fix library wait times. A better transfer would change loan-return intervals and measure library waiting time. That last suggestion is a reviewer rewrite, not generated output.

[All decisions](paired.jsonl) · [Review for every pair](pair-review.csv)

## Why there were two earlier pilots

The first run used the default prompt, the second an experimental analogy prompt. Each had 36 fresh runs, comprising three methods, six starting topics and seeds 7 and 19. The default accepted 5, rejected 25 for grounding and produced 6 invalid evidence responses. The experimental prompt accepted 33, rejected 3 and produced no invalid responses. All three methods selected the very same neighbor for each of the 12 matched starts and seeds. Those trials cannot rank traversal strategies. The different acceptance counts for identical pairs also show that a fixed model seed did not ensure identical text in this environment.

The experimental prompt remains opt-in. It failed a separate live demo by producing a source-like question, and its high acceptance rate included weak analogies. The original prompt remains the service default. The benchmark data records model-reported tokens and wall time, including model loading when it occurred. It is not a controlled latency study.

[Default pilot](pilot.jsonl) · [Experimental pilot](revised.jsonl)

## Reproduction

Use Python 3.12 in the project root with local models running. These commands use a temporary ledger per experiment. The first three generate fresh outputs and refuse to overwrite existing files. The last uses saved observations and needs no model.

~~~sh
python benchmark.py first.jsonl
python benchmark.py second.jsonl --experimental
python paired_benchmark.py pairs.jsonl
python paired_benchmark.py docs/paired.jsonl --report-only --review docs/pair-review.csv
~~~

Each live trial reserves up to 5,632 tokens, two calls, one cycle and 60 seconds. Each experiment has a private, finite allocation of 5,632 times its trial count. This does not debit the persistent agent ledger. The generator uses temperature zero, seed 42 and a 256-token output limit. The two pilot sequences randomize method order with seed 1701. The paired experiment randomizes edge order with the same seed. Source facts, confidence, recall and graph construction are in benchmark.py. Uniform sampling uses eligible links equally. The weighted comparison collocates nodes to neutralize spatial arrival times while retaining target-length and recall scores. The full wave uses computed 3D positions.

Do not reuse the included review for new generations. Rescore the actual text. Next, use a larger held-out graph with deliberately varied distances, multiple generations per pair and independent blinded reviewers. Include tasks where the correct behavior is to abstain. Keep the one-hop experiment separate from a later multi-cycle comparison.
