# Residual energy in the 3D memory graph

Add `--wave energy` to the service command for synchronous branching. Choose `--wave energy-parallel` to split fronts of 256 or more eligible transmissions between two reusable CPU workers. Both have the same semantics. Legacy remains the default. In Python use `adaptive_wave.prepare(web, guard, mode)` before calling `pulse([("node-id",)], guard)`. Use a main guard for scripts spawning processes.

## Transport and focus

Each distinct permitted origin path shares one unit of initial energy. Each hop splits a packet evenly across permitted unvisited neighbors. Parallel evidence for the same edge uses its strongest confidence. For distance d in the adaptive 3D layout, local median eligible distance s (floor 1e-8), and confidence c, transmission is

    (.2 + .8*c) / (1 + .2*d/s + .05*d)

The rest is absorbed. Each arrival deposits 25% of transmitted energy and forwards 75%. Contributions sum at shared nodes. Separate paths retain their own history and first step. After each complete front, the strongest 256 packets continue with deterministic tie ordering. The defaults allow four hops and 8,192 neighbor inspections. Whole neighborhoods that exceed remaining capacity are skipped. This can favor higher energy branches. The report separates pruned energy from dead ends and depth stops. For a nonempty authorized launch, deposits plus absorption, stops and pruning sum to one. Front totals and first-step credits are diagnostics, already included in that balance.

The next-step score multiplies each origin's adaptive prior by the accumulated deposits attributable to that edge, then normalizes globally. Only immediate legal steps enter focus. A fully visited neighborhood ends that branch. All authorization stays in the parent. Only numbers cross into workers, and reduction follows input order. This is a discrete transport heuristic without phase, reflection or interference.

## Paired retrieval experiment

Run `python energy_study.py` to regenerate docs/energy-study.json. Eight identical starts per comparison give 2,240 paired observations over 280 graph configurations. Every fourth graph has 160 nodes. Seeds 5001–5040 cover the first five families. Flat and inverted confidence reuse the same 40 overlap topologies from seeds 5101–5140. The table measures mean percentage of next-step probability assigned to the starting group. Isolated starts score zero. Wins count graphs with higher four-hop scores than adaptive.

| Family | Adaptive | Energy, one hop | Energy, four hops | Wins / 40 |
|---|---:|---:|---:|---:|
| Clustered | 98.11 | 98.71 | 98.73 | 40 |
| Sparse | 85.63 | 86.10 | 86.12 | 35 |
| Hubs | 94.45 | 94.98 | 95.00 | 39 |
| Overlap | 83.97 | 84.69 | 84.74 | 39 |
| Random labels | 15.41 | 15.37 | 15.36 | 20 |
| Flat confidence | 82.12 | 82.44 | 82.46 | 38 |
| Inverted confidence | 76.44 | 75.88 | 75.88 | 10 |

On the first four families confidence carries a small positive label signal by construction. Four hops beat one on 121/160 graphs, adding about 0.03 percentage points on average. Most of the gain comes from the first transmission. Inverting confidence hurt performance. Calibrate confidence against independent relevance judgments before deploying. These tests measure local group retrieval only. They cannot establish thought quality or cross-topic discovery.

## Verification and cost

Run `python -m unittest` and `python energy_timing.py`. On the local 160-node hub graph, 41 paired pulses matched exactly. After warmup, 40 alternating paired starts took a median 7.92 ms serial and 10.88 ms with process parallelism. Transfers outweighed compute savings here. The study parallelizes independent graphs separately. For a live local Ollama smoke check run `python wave_service_checks.py` with the existing project models available.

