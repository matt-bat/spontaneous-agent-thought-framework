# Spontaneous Agent Thought Framework

**v0.5.0 in development · [Latest prerelease v0.4.0-alpha](https://github.com/matt-bat/spontaneous-agent-thought-framework/releases/tag/v0.4.0-alpha) · Python 3.12 · [Unlicense](LICENSE)**

Could staggering school dismissals reduce hallway crowding in the same way that staggered ferry departures ease congestion? This project explores how an agent can find a connection like that in its memories, turn it into a testable question, and leave it for review.

[Release announcement](docs/Release-0.4.0.md) · [Benchmarks](docs/Results.md) · [Roadmap](ROADMAP.md) · [Original proposal](docs/Original-Proposal.md)

## Causal learning preview

Use `--semantic-learn` for [meaning-based retrieval and additional causal checks](docs/Semantic-Retrieval.md). This opt-in mode uses the same approved records as `--learn`.

Use `--cached-learn` to persist authorized mechanism vectors in the agent database or `--adaptive-learn` to additionally weight eligible matches by reviewed outcomes. See the [eight-day simulation and review](docs/Adaptive-Memory.md) for results and limitations.

Try `--explore-learn` for persistent route exploration, recipient and direction checks, and context-weighted feedback. See the [six-arm comparison and free-origin test](docs/Explorer.md) for quality tradeoffs and limitations.

Use `--autonomous-learn` for connected origin selection and persistent application-level duplicate checks. In the [20-day simulated holdout](docs/Autonomous-Origins.md), this mode found 14 distinct strong transfers versus seven for the baseline, with no repeated inbox pairs. Six unsupported suggestions still reached the inbox. Keep review enabled.

Try `--causal` for action and outcome checks or `--learn` for persistent reviewer-approved principles. Read the [operating guide and paired results](docs/Causal-Learning.md) before enabling reuse.

## Development update · Discovering unfamiliar techniques

Can anonymous voting help junior engineers share their views in a design review? Our local model proposed that experiment without needing a predefined category for anonymity.

On 44 synthetic pairs outside our original vocabulary, strict discovery retained **9 useful questions and 5 unsupported ones**. Similarity screening retained 6 useful and 8 unsupported. Discovery trailed on the first panel and led on the second. A single reviewer scored shuffled outputs, so the next step is independent review.

[Inspect the results](docs/Discovery.md) · [Review the questions](docs/discovery-replication-review.csv) · [See the next experiments](ROADMAP.md)

## Try it offline

From a checkout, run the following with Python 3.12. The offline core uses the standard library.

~~~sh
python -B local_demo.py
python -B demo.py
python -B -m unittest
~~~

The first demo uses temporary storage. The second shows how blocking a memory changes the result. To explore the example graph visually, open [viewer.html](viewer.html) locally and follow the [atlas guide](docs/Atlas.md).

## Connect an agent

The host retains control of actions. Run the layer beside an agent through the local API, expose it as MCP tools, or put a gateway between an MCP client and an existing server.

~~~mermaid
flowchart LR
  Agent --> SDK[Python or JavaScript SDK]
  SDK --> API[Local HTTP service]
  Agent --> Companion[MCP companion]
  Companion --> API
  Agent --> Gateway[Optional stdio gateway]
  Gateway --> Server[Existing MCP server]
  Gateway -. Activity and approved observations .-> API
  API --> Graph[Scoped memory graph]
  Graph --> Eval[Evaluator]
  Eval --> Inbox[SQLite review inbox]
~~~

For local evaluation install Ollama, start it locally and pull the two models below. For strictly local inference disable cloud features. Use synthetic data and a private database while testing.

~~~sh
ollama pull qwen2.5:1.5b
ollama pull all-minilm:22m
python -B live_demo.py
~~~

The [host guide](docs/Host-Integration.md) covers authentication, startup, shutdown, SDK calls and optional MCP installation. See the [OpenAPI contract](docs/openapi.json) for other languages. Keep the service on loopback and use a separate database per policy boundary. Idle scheduling requires explicit activation.

## What happens during a wave?

~~~mermaid
flowchart LR
  Start[Approved start] --> Split[Split over permitted links]
  Split --> Loss[Attenuate by distance and confidence]
  Loss --> Credit[Deposit energy and combine arrivals]
  Credit --> Stop{Stop condition met?}
  Stop -->|No| Split
  Stop -->|Yes| Pick[Choose one permitted neighbor]
  Pick --> Check[Evaluate or abstain]
~~~

In energy modes a weak link can pass some energy onward. A denied path receives none. The controller stops when little energy remains or when another hop barely changes the ranking. A single pulse can explore several branches while the agent advances one step.

| Surface | Alpha status | Start here |
|---|---|---|
| Offline graph, journal and policy checks | Reference implementation | [Prototype](docs/Prototype.md) |
| Service, SDKs, MCP companion and gateway | Integration preview | [Host guide](docs/Host-Integration.md) |
| Memory atlas and gateway observations | Interactive preview | [Atlas](docs/Atlas.md) |
| Adaptive, cross-topic, energy and controlled waves | Opt-in experiments | [Controller](docs/Controller.md) |
| Local inference, novelty and scheduling | Opt-in, budgeted | [Local evaluation](docs/Local-Evaluation.md) |
| Relationship checks and refinement | Experimental, English only | [Quality study](docs/Thought-Quality.md) |

The default wave remains legacy. Add `--wave controlled` to the service command to test variable depth. Choose `--validate-relations` for conservative filtering or `--refine` for a draft and a possible revision. The evaluation flags are mutually exclusive. On the development branch, try one of these additional modes with the same local Ollama setup.

| Flag | What it tests |
|---|---|
| `--semantic` | [Directed analogies](docs/Semantic-Pilot.md) with a model fallback |
| `--conceptual` | [New applications](docs/Conceptual-Novelty.md) of eight known technique families |
| `--discover` | [Open-ended discovery](docs/Discovery.md) with evidence checks |

The two novelty studies use different scenarios. Compare methods within a study. All generated questions require review.

## What the evidence supports

The controller took 0.275 ms per median selection against 6.521 ms for four hops. Fixed two hops took 0.260 ms. On 36 synthetic question pairs, filtering removed 14 unsupported questions but did not increase the number of useful ones. [Read the protocols and limitations](docs/Results.md) before choosing a mode.

Contributions are especially welcome on ambiguous analogies, negative controls and independent scoring. Please share synthetic examples, expected behavior, model version and reproduction steps. Keep private memories and credentials out of issues.

[Changelog](CHANGELOG.md) · [Design plan](docs/Thought-Layer-Plan.md) · [Next milestone](ROADMAP.md)
