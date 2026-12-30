# Tuning spatial recall

**Use adaptive for a graph whose links represent meaningful communities. Use cross for a fixed collection of short English facts where repeated subject names obscure shared mechanisms. Keep legacy for untested graph types.** Both new profiles are experimental. They improved retrieval on specific tasks. There is no demonstrated consistent gain in independently rated thought quality.

## Why the old wave had little effect

In the original six-memory graph, the spread from the nearest to farthest eligible neighbor at every origin was under 0.6 units. The fixed two-unit window admitted every neighbor. Dividing distance by 12 then moved only 0.2–1.0% of probability mass relative to a collocated weighted walk. The resulting choices were usually the same.

The new adaptive profile uses 20 iterations of normalized graph diffusion to position nodes along three independent axes. It keeps an explicit origin and uses Euclidean arrival distances. Distance is scaled by the median eligible arrival in the current pulse and clipped at three times that value. The spatial penalty is 16 times this ratio. A second term rewards shared neighbors, normalized by the geometric mean of the two degrees, with gain 32. The existing recall, confidence, similarity, exploration and recency terms still apply. Adaptive rebuilds coordinates within a radius of five. Do not use it if supplied coordinates encode a physical boundary. The local penalty replaces the old fixed arrival window.

Whenever an eligible, unseen destination exists the new profiles renormalize over those destinations. An exhausted branch may revisit a prior memory if still permitted. The immediate-reversal exclusion still applies. Seed selection and path guards remain in place. Review a trusted scoped graph before use. Labels used for evaluation are never inputs to the algorithm.

## 1. Retrieval on synthetic graph families

The development objective was the average probability of choosing a neighbor in the origin's planted group. This is a retrieval proxy. A group match does not establish a novel or useful thought. The graph generator gives related placements a higher probability of an edge, so this task explicitly tests reconstruction of community structure. It favors methods that can exploit that structure.

We tuned 294 profiles including controls on 32 development graphs (seeds 101–108). We expanded the search range when early optima hit the boundary and froze the final choices in frozen-wave.json. Test seeds 1001–1024 were separate. Each graph has 28–96 nodes. The score averages all origins, counting unreachable origins as zero, then averages graphs equally.

| Graph family | Uniform | Weighted | Old wave | Shared neighbors only | 3D only | Adaptive | Wins vs shared neighbors |
|---|---:|---:|---:|---:|---:|---:|---:|
| Clustered | 70.9% | 72.5% | 72.4% | 97.9% | 97.3% | 98.1% | 19/24 |
| Sparse | 62.7% | 64.1% | 64.1% | 77.9% | 79.7% | 82.0% | 22/24 |
| Hubs | 64.4% | 66.0% | 65.9% | 91.3% | 90.0% | 92.7% | 15/24 |
| Noisy overlap | 49.0% | 50.7% | 50.7% | 79.7% | 77.8% | 82.3% | 17/24 |
| **Mean** | **61.8%** | **63.3%** | **63.3%** | **86.7%** | **86.2%** | **88.8%** | **73/96** |
| Random negative control | 14.9% | 14.9% | 14.9% | 14.6% | 15.3% | 15.4% | 15/24 |

Adaptive beat the original wave, uniform selection and the weighted walk on 96/96 structured test graphs. Most of the gain can also be obtained by exploiting shared neighbors without 3D. Adding spatial propagation to the strongest development control contributed **2.09 percentage points** on average. The paired 95% interval was approximately +1.56 to +2.64 points, resampling 24 seed groups with 10,000 bootstrap draws and averaging the four families within each seed. The clustered family alone had an interval crossing zero. Random control differences were inconclusive.

The 3D-only control was independently tuned at 24 iterations and spatial gain 16. The weighted walk keeps recall, target length, connection counts and confidence with zero distance. The strongest nonspatial control adds shared-neighbor gain 32. This experiment neither confirms a five-point advantage over that control nor addresses the original human-quality release criterion.

## 2. Longer walks

Each of 96 additional graphs (seeds 3001–3024) used 12 starting nodes and six random seeds. All policies ran on the same starts. Results are means across 6,912 four-hop walks per policy, not 6,912 independent graphs.

| Policy | Distinct new same-group memories | Repeated visits per walk | Completed four hops |
|---|---:|---:|---:|
| Old wave | 1.51 | 0.035 | 99.5% |
| Shared neighbors with fresh preference | 3.15 | 0.0010 | 99.7% |
| Adaptive without fresh preference | 2.94 | 0.448 | 99.6% |
| Adaptive with fresh preference | 3.22 | 0.00087 | 99.5% |

Adaptive with fresh preference beat the old wave and its own unrestricted version on every graph for distinct relevant visits. It beat the stronger nonspatial walk on 53/96 graphs and tied on two. Repeated visits and broad exploration are separate outcomes. Concentrating a distribution can make repeated runs less diverse even when an individual walk visits more distinct memories.

## 3. Text transfer and actual Ollama proposals

An initial transfer test used 40 authored facts in eight mechanism categories. Local MiniLM embeddings generated a symmetric graph by connecting each fact to its eight highest cosine neighbors and taking the union. Shared subject names overwhelmed mechanism labels. Adaptive scored 10.4%, below the old wave at 24.4%. Using this set for development, we tested 3D diffusion and semantic gains after removing recurring leading subject words from the embedding input. The best development score was 51.4%. The original facts were unchanged.

The cross profile freezes eight diffusion steps, spatial gain eight and semantic gain eight. Each node nominates three strongest masked associations to construct layout coordinates. Sampling still uses the original eligible links. A separate 36-fact collection with six new domains and six new mechanisms was then evaluated once.

| Method on fresh text | Probability of matching mechanism |
|---|---:|
| Adaptive on original links | 5.1% |
| Old wave | 33.4% |
| Uniform | 33.9% |
| Masked embeddings, gain eight, no space | 58.5% |
| Masked embeddings, gain 32, no space | 73.2% |
| Cross-topic 3D | 74.3% |
| Highest masked cosine, deterministic | 75.0% |

The cross profile beat legacy on 30/36 origins, but beat the stronger probabilistic semantic control on only 17/36. Deterministic nearest-neighbor matching had the highest mean, although it always selects the same first destination. Only one text graph represents each set. The repeated-subject heuristic assumes short English observations and can remove relevant information. The experiment does not establish general superiority.

For the live proposal check, one origin per held-out mechanism and seed seven were fixed for all methods. Qwen2.5 1.5B generated one response for each of 15 distinct selected pairs. Repeated selections reused the response. MiniLM 22M handled semantic checks. All methods used the same original prompt and the two selected facts for the novelty corpus. No attempts were retried.

| Method | Matching selections | Passed model gates | Both matched and passed |
|---|---:|---:|---:|
| Uniform | 3/6 | 5/6 | 3/6 |
| Legacy | 4/6 | 4/6 | 3/6 |
| Masked semantic, gain 32 | 5/6 | 2/6 | 2/6 |
| Cross-topic | 5/6 | 2/6 | 2/6 |
| Nearest | 5/6 | 2/6 | 2/6 |

A matched proposal asked about repurposing a farm's leftover stalks as a bakery pudding ingredient. This illustrates a serious limitation of the proxy. A shared mechanism and a well-formed question do not guarantee a sensible or safe transfer. The live screen is too small to justify changing the default. These are advisory synthetic tests only.

## Run the profiles

Use the service setup in docs/Host-Integration.md. With a configured token, the following foreground commands are alternatives. Stop the service before indexing. Use separate private files per graph and policy scope.

~~~sh
python thought_service.py --snapshot memory.json --database adaptive.sqlite3 --wave adaptive --allow-atlas
python wave_cross.py memory.json --database cross.sqlite3 ../cross-index.json
python thought_service.py --snapshot memory.json --database cross.sqlite3 --wave cross --wave-index ../cross-index.json --allow-atlas
~~~

Cross indexing calls local Ollama with up to 128 populated facts. It reserves 512 tokens per fact from the specified SQLite ledger with a 65,536 daily and per-index cap. Avoid competing processes using this ledger. Only use authorized, prefiltered data. Index files contain IDs, similarity scores and a graph digest. Keep them private. A stale index is rejected. Cross mode disables live observation ingestion. Rebuild from a new authorized snapshot and use a fresh database after access or content changes. The normal worker still enforces generation budgets. Use the adaptive profile for changing topologies. Omit --wave for legacy behavior. Both SDKs report the active wave through capabilities.

## Reproduce and inspect

The package includes the raw results in docs/. The following commands write new files. Use a fresh checkout directory or new output names. The last four commands require the local models. Benchmark ledgers are isolated, not charged against a running agent.

~~~sh
python -B -m unittest
python wave_study.py new-profile.json
python wave_study.py new-profile.json --evaluate fresh-graphs.json
python wave_paths.py fresh-paths.json
python wave_transfer.py docs/frozen-wave.json fresh-transfer.json
python cross_study.py fresh-text.json
python wave_questions.py fresh-text.json fresh-questions.json
python wave_service_checks.py
~~~

The primary files are frozen-wave.json, held-out-wave.json, wave-paths-paired.json, wave-transfer.json, cross-holdout.json and wave-questions.json. Earlier wave-profiles.json and wave-paths files record development attempts. The text corpus is in wave_fixtures.py and cross_study.py. The stored results are observations from this environment. Repeated local model output may vary.
