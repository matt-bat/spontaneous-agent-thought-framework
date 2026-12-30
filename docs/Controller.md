# Adaptive propagation controller

Use `--wave controlled` on the service or `prepare(web, guard, "controlled")` in Python. Legacy remains the default. The controller is opt-in because measured gains depend on the baseline. It uses the standard energy model and confidence values. ControlledWeb(base, parallel=True) enables numeric worker processes for already scoped Python graphs.

## Decisions and constraints

The controller stops if the residual front falls below 3.5% of launch energy. Otherwise it compares the normalized first-edge credits before and after each hop using total variation. For competing routes, stop when the shift is at most 0.008 + 0.025 times the fraction of repeated destinations + 0.02 times min(1, arrivals/128). Dense, converging fronts therefore need stronger evidence to justify another hop. A single corridor can continue until exhaustion, low energy or the cap. The default ceiling is six hops, 256 retained paths per front and 8,192 neighbor checks. Thresholds are engineering choices frozen before this test. Resistance influences the residual energy. No confidence calibration is applied in controlled mode.

Inspect pulse.fronts, pulse.stop_reason, pulse.pruned and pulse.accounted. Early stops book the remaining energy as stopped. Hard permission checks and the immediate-neighbor focus rule still apply.

## A/B/+ comparison

The experiment paired eight starts on each of 224 new graphs, 32 each for clustered, sparse, hubs, overlap, flat confidence, inverted confidence and random controls. The first six families have equal weight in this table. Mass is the exact probability assigned to immediate neighbors in the origin's group. Timing measures median selection time with four independent graph jobs, excluding layout and model calls.

| Arm | Same-group mass | Median ms | Live acceptance | Live grounded | Live useful |
|---|---:|---:|---:|---:|---:|
| C fixed 1 | 87.570% | 0.094 | 78.69% | 15.31% | 5.19% |
| D fixed 2 | 87.566% | 0.260 | 78.76% | 15.39% | 5.22% |
| H fixed 2, confidence shrunk | 87.565% | 0.256 | 79.09% | 16.28% | 6.04% |
| B fixed 4 | 87.583% | 6.521 | 78.77% | 15.40% | 5.22% |
| X controlled | 87.566% | 0.275 | 78.76% | 15.39% | 5.22% |

Of 1,536 structured starts, 1,487 finished at two hops, 32 at three, 11 at four and six at five. Stability stopped 1,515 and low energy stopped 21. Relative to D, X changed mean mass by −0.00016 percentage points (95% paired bootstrap interval −0.00047 to +0.00014). Relative to B, X lost 0.0175 points (−0.0248 to −0.0109) while taking about 1/24 the median time. On inverted confidence H beat X by 0.60 points. Intervals use 3,000 graph resamples stratified by family, without multiplicity correction. These results support fixed two hops for routine use and controlled mode when deeper reach on selected paths matters. They do not establish a universal winner.

## Actual Qwen outputs

Local Ollama 0.40.26 ran qwen2.5:1.5b through the experimental LocalEvaluator with temperature zero and seed 42. The six-fact benchmark has 24 directed neighbor pairs. Each pair received a fresh consideration with source duplicate checking, no prior proposals and one shared output across all methods. Two outputs failed duplication checks and three failed grounding. I rated the 19 accepted questions before calculating arm yields. Ratings in controller-review.json are [grounding, usefulness] from 0 to 2. Grounding requires both facts and a coherent analogy. Usefulness requires a specific testable intervention and outcome. A partial match scores 1, an unsupported or absent element scores 0. Only two earned both 2s. I interpreted the staggered-restart proposal as transferring the timing technique to server retries. The other proposed reserving power capacity by analogy with clinic slots.

The live columns weight the observed decisions by each arm's exact target probabilities with equal starting facts. They are expected yields per attempt, including rejections, not independent trials per arm. X and D made identical choices in distribution here. H's higher yield rests on just two useful outputs. A single reviewer, a small synthetic corpus and one inference per pair cannot establish a quality winner. A stronger next test would include multi-cycle proposals from graphs where the controllers diverge and independent blinded review.

## Reproduction

Run python -m unittest and python controller_trial.py from the project root. The latter reads docs/controller-trial.json if present. In a fresh copy move that file aside to repeat timings. abplus.py contains the fixed arms. Raw trial values are [mass, exploration, microseconds]. The live JSONL contains responses and rejection reasons. For fresh model outputs use paired_benchmark.collect with a new pathlib.Path and the local models running. Re-score fresh outputs before using the ratings. Run python wave_service_checks.py for a separate end-to-end smoke test.

