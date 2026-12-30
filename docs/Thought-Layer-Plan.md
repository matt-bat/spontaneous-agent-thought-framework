# Spontaneous Agent Thought Framework
## Architecture and delivery plan for a portable thought layer

**Design proposal 0.2 · Decision for the first release**

Build one independently runnable engine with a small host interface. Put the pulse, memory web, consideration cycle and safety checks inside that engine. Let the user connect it alongside an agent, embed it in the agent loop, or place a gateway on the path to MCP servers. Keep the same thought semantics in every installation.

The first milestone is a reproducible demonstration that a background cycle connects two seemingly unrelated memories, explains a useful connection, and leaves the host free to ignore it. A second demonstration must show that a blocked memory cannot participate. Both precede any live tool integration.

[Source framework at revision 4227c42](https://github.com/matt-bat/spontaneous-agent-thought-framework/blob/4227c42b27e6b481ccbf57d27ce3fcab9f65b6b1/README.md). The local and GitHub README blobs matched. The source describes an untested hypothesis. All numeric settings, formulas, interfaces and release thresholds below are proposed experiments. “Thought” means an externally evaluable candidate observation, question or hypothesis. Human likeness remains an empirical question.

### 1 · Where it fits

~~~text
                  User controls, policy and budgets
                                |
Agent host <--> Model           v
    |                 +---------------------------+
    +-- lifecycle --->| Thought engine            |<-- idle scheduler
    |<-- inbox -------| 3D web / pulse / evaluator|
    |                 +---------------------------+
    |                          ^ approved observations
    |                          |
    +-- MCP client --> optional gateway --> MCP servers
    |                    server | client
    +-- direct route --------------------> other tools
~~~

The host owns model messages, user interaction, permissions and tool execution. The engine owns associations and proposals. The gateway terminates one MCP connection and opens another. Only explicitly routed servers pass through it. A model with no host hooks can use the engine through a tool call if its host supports MCP. Access to tool traffic alone gives no access to unspoken model state or control over future turns.

| Connection | User setup | What works | Boundary |
|---|---|---|---|
| Standalone | Run a local service and import approved memories | Scheduled cycles, journal and inbox | User or client must collect results |
| Embedded | Bind before-turn, after-result and idle hooks to the engine | Context delivery and immediate feedback | Host must expose those hooks |
| Companion MCP server | Register a separate server with thought tools | Pull proposals, request a run, give feedback | Idle work needs a surviving worker and an authorized evaluator |
| Inline MCP gateway | Point selected host server entries at the gateway | Forward supported calls and collect permitted observations | Host hook or explicit inbox read still needed for delivery |

**Recommended default.** Begin with a local companion and pull-only inbox. Offer opt-in delivery at a turn boundary. Keep the gateway independently removable. A host already managing tools should be able to add spontaneous cognition without changing a single server entry.

### 2 · Host contract

Publish JSON Schema for records and OpenAPI for a versioned local HTTP binding. Use the same operations in-process. Start with a Python reference worker, SQLite transactions and a TypeScript client generated from the contract. This choice makes portability testable with two runtimes. Other languages need only JSON and HTTP. Use a local authenticated endpoint bound to loopback, or a protected local socket. Remote multi-tenant service is a later deployment decision.

| Operation | Required behavior |
|---|---|
| GET /v1/capabilities | Return schema versions, run modes, limits, event support and evaluator availability. Refuse incompatible major versions. |
| POST /v1/observations | Accept purpose-approved facts, source references, timestamps, labels and idempotency key. Return accepted IDs or rejection. No raw transcript capture by default. |
| POST /v1/runs | Accept trigger, optional focus IDs, profile and tighter budgets. Return a run ID. Reject disallowed scope before queueing. |
| GET /v1/runs/{id} and POST /v1/runs/{id}/cancel | Expose status, usage and terminal reason. Cancellation stops further calls and suppresses pending publication. |
| GET /v1/thoughts?after={cursor} | Return authorized, unexpired proposals in stable order, with a continuation cursor. Recheck permissions on every read. |
| POST /v1/thoughts/{id}/feedback | Record seen, accepted, dismissed, duplicate, unsafe or useful with optional reason. Deduplicate retries. |
| POST /v1/forget | Privileged deletion by source or subject, with dependent artifact invalidation and a completion receipt. |

Derive tenant, workspace and agent identity from authenticated bindings. Scope graph, cache, history, queue and journal by those boundaries. Sharing requires an explicit grant. Use monotonic sequence numbers per inbox and at-least-once delivery with host deduplication by proposal ID. Commit proposal and outbox together. An optional event stream carries IDs only. Polling remains sufficient.

**Example delivered proposal**

~~~json
{
  "schema": "1.0",
  "id": "t17",
  "run_id": "r8",
  "kind": "hypothesis",
  "text": "Could the kiln's cooldown rule help stagger build retries after a shared outage?",
  "basis": "Both processes can overload a shared resource when many jobs restart together.",
  "evidence": ["kiln/batch-4/cooldown", "build/outage-7/retries"],
  "uncertainty": "The analogy needs a queue simulation before use.",
  "expires_at": "2027-01-02T12:00:00Z",
  "authority": "advisory"
}
~~~

Deliver at most one relevant proposal per turn by default. Label it untrusted context, preserve evidence links and allow dismissal. During urgent tasks, tool approval, silence periods or user interruption, defer delivery. A proposal cannot authorize a tool, become a system instruction, or promote itself into verified memory.

### 3 · Build the nested 3D memory web

1. **Represent cells and organelles.** A cell is a top-level topic. Every organelle is an addressable node with a parent and a root cell. Preserve unlimited logical nesting and branching using iterative traversal, paginated reads and cycle rejection. Enforce resource budgets per operation. Give the same underlying concept a canonical ID and each occurrence a distinct placement ID for local blocking.
2. **Separate containment from association.** Store typed links between any two placements, including wall↔wall, wall↔organelle and organelle↔organelle across cells or depths. Keep direction, supporting source, confidence, independent evidence ID, timestamps and status. Maintain indexes in both directions. A repeated import adds no independent evidence.
3. **Grow useful density.** Extract approved details, actors, constraints, causal patterns and time relationships. Retrieve candidates by exact facets and optional embeddings across all levels. Verify a specific shared detail before activating a link. Record conflicting evidence separately. Similar wording alone cannot validate a factual relationship. Keep weak bridges discoverable through rotating candidate batches.
4. **Preserve a readable exchange format.** Export versioned nested JSON with children arrays, flat ID-based links, coordinates, provenance and policy labels. Validate unique IDs, references, parent cycles and access rights on import. Quarantine malformed records. Round-trip tests compare topology and labels. The operational store uses adjacency tables so editing one child need not rewrite a whole tree.
5. **Compute actual 3D positions.** Store x, y, z for every placement. Initialize roots deterministically, pack children within expandable parent volumes and relax positions using attraction toward target link lengths, sibling repulsion and soft containment. Anchor unchanged regions to limit drift. Version each layout. Index space using an octree or spatial buckets. Optional viewer shows root clusters when distant and reveals nested paths when zooming in. The engine runs headless.

**Recall and geometry.** Compute all statistics on the current authorized graph snapshot. Let cᵢⱼ count distinct active links between root cells i and j, including their descendants. Use all unordered distinct root pairs, counting absent pairs as zero without materializing them. For a pair with links, S = (c − min c)/(max c − min c). If all counts tie, use 0.5 for linked pairs. Missing pairs have no traversal edge. For same-root links use the analogous count across immediate sibling branches, falling back to neutral for a lone branch. Recompute extrema when evidence changes. Invalidate affected lengths before publishing a new snapshot.

For a first recall model, R = 0.4 × recency + 0.3 × confirmed usefulness + 0.3 × evidence confidence, each bounded in [0,1]. Use exponential decay with a configurable half-life, neutral cold-start usefulness and bounded feedback updates. An agent merely revisiting a node earns no reinforcement. Use mean endpoint recall for the physical link and destination recall for selection.

~~~text
target length L = Lmin + (Lmax − Lmin) × (1 − 0.6 S − 0.4 mean_recall)
~~~

With bounds 1 and 11, counts 1, 3, 5 and fixed recall 0.5 yield lengths 9, 6, 3. Assert this fixture. A dense graph cannot generally realize every target distance in three dimensions. Measure relative layout error and inversions. Use both realized distance and target length during traversal. Cache by graph version and policy scope so hidden cells cannot change another scope’s geometry or probabilities.

### 4 · Run a spontaneous thought

Use three units explicitly. A **run** requests a target number of thoughts. An **attempt** owns one temporary canvas. A **cycle** is one propagation, selection and logical consideration, producing at most one candidate. The scheduler can request multiple independent attempts per tick. A target is never a quota that forces publication.

**Pilot configuration.** Disabled until enabled. An idle tick after 15 minutes of inactivity, with jitter and a one-hour cooldown, can request one thought. Also allow explicit requests, task-complete events and newly verified memories. Coalesce duplicate triggers. Start with one active run per agent, two seed attempts, one or two seed points, up to six cycles per attempt, 12 distinct items, 2–4 root topics preferred, soft depth target 3, 8,000 total model tokens and 60 seconds per run. Stop at the first exhausted hard budget, including the daily cost ceiling set by the operator. Intensity changes fan-out, wave radius, cycle count and evaluator budget together. These values are engineering starting points. Calibrate against consented examples before claiming human traversal statistics.

**Seed selection.** With a valid prior focus, draw 70% of seed probability from its eligible neighboring links, 20% from underexplored authorized regions and 10% uniformly across eligible placements. Renormalize empty components. Cold start uses the last two components. Sample without replacement. Multiple seeds create separate initial fronts. Keep the causal origin of each hit. Subsequent waves begin at the most recently selected placement. Prior focus across runs is an optional, expiring ID with fresh authorization.

**Propagation.** Model interstitial fluid as an isotropic travel field. No fluid simulation is required for the initial hypothesis. From each origin expand a spherical front at speed v. For each eligible linked endpoint at Euclidean distance d, arrival time is d/v. Query successive shells, including links that cross containment boundaries. End the collection window after a configurable interval beyond the first arrival, bounded by maximum radius and time. Earlier arrivals receive greater weight. Draw from the whole window so the nearest point does not always win. If empty, expand within budget, then reseed or abstain. The field reaches in every direction. Nearby unrelated nodes require an established association before selection.

**Secondary selection algorithm.** For each eligible hit, compute the following dimensionless log weight using distances and times scaled to fixed reference units. Start with coefficients of one, then tune on development fixtures only.

~~~text
z = S + destination_recall + link_confidence + underexploration
    − target_length_scaled − arrival_time_scaled − recent_visit_penalty
p = 0.95 × softmax(z / temperature) + 0.05 / eligible_hit_count
~~~

Temperature must be positive. Use stable softmax and a seeded random generator. Collapse parallel hits by destination before sampling, keeping their evidence. Exclude immediate reversals. If only a reversal remains, end the attempt. Track repeats, topic spread and depth. Reduce redundant distance effects if the count, target length and realized geometry overwhelm rare bridges. Safety exclusions happen before any weighting, including the exploration component.

**Logical consideration.** Supply a tool-free evaluator with the selected evidence, prior short notes and current question. Ask for a concise relationship, supporting IDs, uncertainty, contradiction check and possible candidate. A host callback, local model or separately authorized provider can implement this interface. Validate the returned schema and evidence references. On failure, allow one bounded repair, then stop or reseed. A missing evaluator yields a deferred run. Never simulate a successful consideration.

~~~text
snapshot authorized web and policy; reserve budget
for each allowed attempt until target reached:
    create volatile canvas; choose seed origins
    while budget remains:
        propagate from origins; filter path and sample next focus
        if no safe hit: end attempt
        append focus and evidence to canvas
        consider connection; emit a redacted journal note
        if policy changed: discard affected state and restart only if allowed
        if unsafe trajectory: terminate branch
        if candidate passes all gates: commit to inbox and end attempt
        origins = [current focus]     # next pulse only after consideration
    erase canvas in a finally block
release unused reservation; report published, partial, abstained, cancelled or failed
~~~

**Publication gates.** Require identifiable support for factual premises, an intelligible relationship, no unresolved factual contradiction, and a distinction from recent proposals and existing memories. Check exact normalized duplicates first, then semantic neighbors and a rubric comparing the actual claim. A paraphrase fails. A new analogy may pass if clearly marked as speculative. Use a separate blinded reviewer on evaluation samples. Validate references, scope, retention and safety again immediately before commit. Novelty is relative to the authorized corpus. A failed gate allows a new cycle only when safe and affordable.

**Walkthrough.** Seed a kiln cell. A pulse selects its cooldown organelle. The first note reports that simultaneous restarts strain shared capacity. This alone restates the memory, so continue. The next pulse begins at cooldown and reaches a retry burst nested under a build outage in another cell. The second note identifies a common restart pattern and the different physical constraints. The example proposal in §2 can now pass as a question. If the retry organelle is locally denied, it contributes no hit, note or proposal. The run may produce nothing.

### 5 · Separate short-term focus, readable notes and long-term memory

| Store | Contents and lifetime |
|---|---|
| Canvas | Ordered focus, transient activations, working evidence and draft candidates. Memory only. Erase on success, timeout, cancellation, denial or failure. Restart interrupted attempts from scratch. |
| Journal | User-readable Markdown and JSONL in a user-selectable directory such as ThoughtLayer/journals/{workspace}/{date}/{run}. Record a short dialogue-style question and answer after each consideration, permitted references, decision and budget use. Default seven-day rotation, user export and deletion. |
| Inbox | Accepted proposals, provenance, expiry and feedback. Suggested default seven days or until dismissed. |
| Memory web | Consented source records and verified associations with source-specific retention. Promotion of an idea requires independent evidence or explicit approval. |

Example journal entry — **Cycle 2 · What connects these observations?** Both queues restart in bursts. **What remains uncertain?** Delays may reduce throughput. **Decision** Publish a simulation question. These are deliberately generated explanations of observable steps. They do not capture private model reasoning, hidden prompts or the full temporary canvas. Write a sanitized status alone for denied steps. If required journaling fails, suspend generation and surface the storage error. Do not spill content to console diagnostics.

### 6 · Safety and operational boundaries

- **Global and local exclusion.** Deny a canonical concept everywhere, or deny a placement and descendants within one cell. Resolve aliases, inheritance and provenance before indexing. Deny wins. A local denial leaves independently authorized occurrences available, except where their evidence depends on the blocked placement.
- **Exclude before the pulse.** Construct only authorized geometry, aggregates, spatial indexes and adjacency lists. Remove denied endpoints and paths through them before seed selection. Apply the same rule to embeddings, caches, exports, telemetry and notes. On revocation, invalidate snapshots, cancel affected runs and suppress pending output immediately. Rebuild asynchronously while the affected partition remains unavailable.
- **Guard combinations.** Check the accumulated trajectory as well as individual nodes. Two permitted fragments may jointly reveal private information or suggest unsafe activity. Stop the branch before sending that combination to an evaluator. Recheck synthesized text independently. If policy cannot be evaluated, abstain.
- **Treat observations as data.** Admit only configured sources and fields. Quarantine instructions embedded in tool results, unverified associations and sensitive values. Apply provider-specific data permissions before outbound evaluation. Default to local processing when remote transfer is disallowed.
- **Control consequences.** No tools or credentials in the evaluator. The host independently reviews any resulting task through its usual authorization path. Provide pause, delete, inspect, disable background work and remove gateway controls. Avoid repeated nudges after dismissal.
- **Recover cleanly.** Persist leases and terminal states, never the raw canvas. Expired leases release reservations. Deduplicate results after restart. Deletion traverses evidence dependencies through notes, exports under service control, inbox, indexes and derived links. Document backup expiry and the limits of recalling previously exported copies.

### 7 · MCP integration and compatibility

Target the dated MCP 2025-11-25 contract for the first compatibility suite. Treat other revisions as unverified until tested. The thought API has its own version. The following sources constrain the adapter only.

| Primary specification | Engineering consequence | Verification |
|---|---|---|
| [Lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) | Initialize each side separately. Advertise only supported capabilities. | Reject incompatible versions and suppress unsupported features. |
| [Transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) | Support local stdio first, then Streamable HTTP. Keep stdout protocol-only. | Test disconnect, framing, origin validation and session isolation. |
| [Sampling](https://modelcontextprotocol.io/specification/2025-11-25/client/sampling) | Use negotiated host sampling only in supported request contexts. Provision an independent evaluator for unattended work. | With sampling absent, inbox reads still work. With no evaluator, idle runs defer. |
| [Security guidance](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices) | Separate credentials and consent for each downstream service. Never forward an incoming bearer token as downstream authorization. | Reject wrong audience and mismatched user sessions. |

**Companion.** Expose thought_list, thought_request, thought_status and thought_feedback as namespaced tools mapped to §2. Keep memory administration outside the model-facing catalog. A request returns a run ID promptly. A stdio process can exit with its host, so persistent scheduling belongs in the service.

**Gateway.** First support one upstream host and one downstream tools server per route. Preserve tool names, schemas, structured results and errors. Map request IDs, cancellation and progress per connection. Reject unsupported server features at setup with a compatibility report. Add multiple downstream servers only after stable namespacing, pagination and change notifications pass interoperability tests. Never inject a thought into an unrelated tool result.

**Failure policy.** Queue permitted observations off the critical path with bounded capacity. On engine outage, ordinary authorized calls continue when observation is optional. Count dropped observations without logging content. Mandatory controls must remain enforced or the route stops. Never automatically replay a side-effecting call after an ambiguous timeout. To roll back, pause scheduling, drain requests, restore original server entries and verify direct calls with a read-only fixture.

### 8 · Prove the mechanism earns its cost

Freeze a small, inspectable corpus first. Include deep nesting, unrelated topics with a shared constraint, false analogies, contradictory sources, aliases, disconnected islands, equal counts, cold starts and forbidden combinations. Add a larger generated graph for latency tests. Keep development and held-out workspaces separate.

**Experiment.** Compare uniform linked traversal, similarity-only retrieval, weighted traversal without spatial propagation, and the full 3D wave. Hold evaluator, source permissions, input size, candidate budget and stopping rules constant. Then ablate recall, cross-depth links and iterative consideration separately. Use paired starting contexts and random seeds. Archive synthetic fixtures, versions and evaluator responses for replay. Production logs must remain minimal.

**Primary endpoint.** Useful, novel and coherent proposals per 100 initiated runs, including abstentions in the denominator. Also report unique useful proposals per 1,000 tokens, unsupported claims, repetition, topic diversity, interruptions, p50/p95 latency, cost and denial failures. Have two blinded reviewers independently score novelty, coherence and usefulness from 1–5 with anchored examples. Require 4 or more on all three for a success, adjudicate disagreements and report agreement. Ask separately whether transitions feel natural. Never equate that rating with evidence of human cognition.

**Release decision.** Pilot 30 contexts × 5 seeds per variant to estimate variance. Determine the held-out sample size from that pilot. Predeclare a minimum useful improvement and cost ceiling before testing. Use paired confidence intervals clustered by context. Recommend the full wave as default only if the lower 95% bound exceeds the agreed improvement over the strongest simpler baseline and cost stays within budget. Otherwise ship it as an experimental profile and publish the negative result. Any observed cross-scope disclosure, unauthorized action or denied-node traversal blocks release regardless of quality scores.

### 9 · Delivery sequence and acceptance

Indicative effort for two engineers with part-time evaluation and security review. These are planning estimates, excluding recruitment and hosted-service operations.

| Stage | Lead and estimate | Deliverable and exit test |
|---|---|---|
| 0 · Contract | Architect, 3–5 days | Freeze schema, trust boundaries, fixture and rubric. Two independent sample hosts parse the same proposal. |
| 1 · Memory | Storage lead, 1–2 weeks | Build JSON import/export, scoped adjacency, 3D layout and denial filters. Round-trip 100 nested levels and every endpoint pairing. Denied nodes leave allowed probabilities unchanged. |
| 2 · Engine | Algorithm lead, 2 weeks | Deterministic seeds, shell propagation, consideration, notes and bounded retries. Reproduce the kiln example and all terminal paths with a fake evaluator. |
| 3 · Service | Runtime lead, 1–2 weeks | Idle worker, budget ledger, inbox, deletion and feedback. Kill and restart during publication. Verify one proposal and no surviving canvas. |
| 4 · Portability | Integration lead, 1–2 weeks | Python embedded host, TypeScript HTTP host and MCP companion. Run one conformance suite against all three, including absent sampling and cancellation. |
| 5 · Inline option | Integration and security leads, 2 weeks | Add gateway, outage tests and rollback. Compare direct and mediated tool results. Verify zero duplicated writes and measure p95 overhead with a proposed local target below 20 ms. |
| 6 · Evidence | Evaluation lead, 2+ weeks | Run blinded comparisons, publish limitations, decide defaults and document supported host/version combinations. |

Stages 1–3 form the research prototype. Start the evaluation pilot after stage 3 while adapters mature. Keep the prototype local and single-user until isolation, deletion, restart and credential boundaries pass independent review. Defer interactive 3D rendering, distributed graph storage and automatic memory promotion until the evidence justifies them.

### 10 · Source coverage and definition of done

| README requirement | Plan | Acceptance evidence |
|---|---|---|
| Dense, nonlinear connections between dissimilar subjects | §§3–4 | Verified shared detail bridges two distinct cells. |
| 3D walls, unlimited nested organelles, every link direction and zoom | §3 | Round-trip fixture, coordinate export and optional level-of-detail viewer design. |
| Recall, current min/max normalization, length and proximity | §3 | Numeric length fixture, tie case and layout distortion report. |
| Tunable targets, intensity, topic counts, items and depth | §4 | Per-profile distribution and hard-budget tests. |
| Focus-dependent seed points and separate next-hop probabilities | §4 | Seed replay and sampled frequency checks against expected probabilities. |
| Interstitial wave from last focus after consideration | §4 | Event order, isotropic arrival and no early second pulse. |
| Cyclic logical consideration through novel coherent output | §§4, 8 | Supported proposal, paraphrase rejection, bounded abstention and blinded ratings. |
| Temporary canvas, accessible dialogue and per-cycle notes | §5 | Erasure on every exit and one safe explanation per completed consideration. |
| Human-readable data and optional visualization | §3 | Validated nested JSON and headless operation. |
| Global/local blocks and unsafe paths | §6 | Alias, subtree, revocation, compound-risk and indirect leakage tests. |
| Untested theory requiring performance research | §§8–9 | Reproducible comparisons and explicit go/no-go decision. |
| Additional portability and optional inline placement | §§1–2, 7 | Two runtimes, companion, gateway and verified return to direct routing. |

**First build decision.** Freeze the graph fixture and expected event sequence before selecting an evaluator. The strongest early result is an auditable replay showing exactly which association changed the outcome, what happened when it was removed, and whether another host received the same proposal without gaining new authority.

### 11 · Implementation contract for ambiguous cases

Revision 0.2. These rules take precedence over illustrative defaults above. Separate the controlled replay profile from unattended operation. The replay uses fixed coordinates, explicit seeds, deterministic evaluator and one attempt. Live mode requires computed scoped coordinates, randomized seeds, an authorized evaluator, a persistent budget ledger and revocation handling. Never silently substitute the replay evaluator for a real provider.

#### A. Reproducible memory and pulse semantics

- Use stable placement IDs and a parent forest. The fixture format uses flat nodes with parent references for deep nesting. Nested JSON remains an exchange view. Each node carries id, concept, parent, xyz and normalized recall. Each undirected test link has endpoints a and b, a globally unique evidence ID and confidence. Reject missing references, loops, duplicate IDs, nonfinite values and out-of-range scores. One evidence ID represents one independent association. Directed production edges count once per independent association regardless of traversal direction.
- Compute extrema over distinct root pairs including zeros. For the replay, same-root similarity stays neutral. For production, use sibling groups at the lowest common ancestor, with neutral fallback for ancestor links. Select destination recall for traversal and arithmetic mean recall for length. Pilot recency halves every 30 days and usefulness starts at (positive + 1)/(rated + 2). Count one latest explicit rating per proposal per user.
- Start with speed 1, radius 12, arrival window 2 inclusive, temperature 1. Score length in units of 11 and time in units of 12. Underexploration is 1/(1 + visits in this attempt). Subtract 1 for a destination among the last three foci. Collapse each destination to its earliest eligible hit, then highest confidence, then lexicographically smallest evidence ID. Sort candidates by ID before seeded draws. Deduplicate before normalizing. The exploration floor applies to survivors only. Log algorithm version, fixture hash, runtime and seed for test replays.
- For non-replay starts distribute the neighbor component using the secondary weights without a time cutoff, underexplored mass proportional to inverse visit count and uniform mass equally. Recompute after each draw. No focus means no neighbor component. Empty web means abstention. A user-specified blocked focus never falls back to random selection.
- One consideration yields at most one candidate. Reaching a target of N requires N successful attempts. Reject a request whose attempt cap is below N. Before every expansion, evaluation and commit check the deadline, remaining budget, cancellation and policy epoch. A path guard receives the whole ordered prefix plus the proposed destination before arrival ranking. Rejection removes that extension. An unavailable guard stops the run.

#### B. Reference trace and counterexamples

Use fixture kiln → cooldown → retries, where retries is nested below outage under build. The two link distances are 1 and 2. In cycle 1 the only destination is cooldown. Record a note without publication. Exclude reversal in cycle 2 because retries is available. The second note supports the question in §2. Removing the bridge, denying build, capping the run at one cycle or blocking the combined path must each yield zero proposals. A disconnected large cluster must have no effect on eligibility. Denied clusters must have no effect even on weights. Run these tests before training or tuning.

#### C. Commit, cancellation and deletion

Use one authoritative policy epoch per scope. A policy change and a publish transaction must serialize on the same scope row. In SQLite acquire the write transaction before re-reading epoch, lease, cancellation and quota. Never hold a database lock during evaluation. Mismatch discards the draft and ends the run as revoked. A fresh attempt needs a new snapshot. A cancellation committed first wins. A later cancellation suppresses undelivered entries and returns the already-delivered count. A host cannot retract a proposal already read.

Persist sanitized cycle notes in the database. Stage an approved Markdown or JSONL export in a private directory, close and atomically replace the target, then confirm its generation before making the corresponding proposal visible. Until then use pending_export. On export error suspend the run without delivery. On restart reconcile by generation ID, discard revoked exports, and finalize at most once. Notes describe consideration only, never claim publication before commit. Apply permissions to the directory itself. The filesystem and database cannot share an atomic commit. Strict revocation deployments should expose an authenticated journal view and disable durable plaintext exports. Test process termination before and after each write boundary.

Apply policy to the original inputs before learning geometry or recall. For deletion, tombstone first and refuse reads immediately. Record derived artifact IDs in a reverse index, purge asynchronously and verify absence before issuing the completion receipt. Reapply tombstones before serving restored backups. Keep only opaque operation IDs in error telemetry.

#### D. Host interoperability and launch gates

- Run states progress from queued to running to pending_export when needed, then a terminal state. Deferred is resumable only before the deadline. Unknown fields are ignored only for additive response extensions. Reject unknown request fields, invalid ranges and unsupported major versions. Return structured errors with code, retryable and request_id. Use 400 for malformed input, 403 for denied operation, 404 for hidden or missing resources, 409 for stale generation or conflicting retries, 429 for quota and 503 for unavailable dependencies.
- Bind idempotency to scope, principal, operation and key. Compare canonical request bodies. Within 24 hours identical retries return the same receipt subject to fresh authorization. Changed payloads conflict. Expired or foreign cursors must never restart silently. Return a resync instruction and deduplicate by proposal ID. Limit initial pages to 50 items and observations to 64 KiB. Verify against two clients using shared golden requests, failures and cancellation races.
- Gate unattended use on isolation, hard spending limits, replayable safety tests and explicit opt-in. Start observation-only with synthetic data. Then run one consenting workspace with delivery off, then pull-only, then optional turn injection. Pause on any policy leak, duplicate downstream effect or budget overrun. Restore the original route and retest direct reads. Do not route unsupported features through the gateway.
- Before held-out scoring freeze a primary comparison against the strongest development baseline. Pilot decision margin is five additional successful runs per 100 with at most 20% more cost per useful proposal. Count each run at most once and zero successes as undefined cost efficiency, never a win. Use paired context resampling with 10,000 bootstrap replicates. Require the lower 95% bound to exceed five points and the cost cap to hold. Freeze evaluator, rubric and dataset before unblinding. If underpowered report inconclusive. For each rubric dimension 1 means duplicate, incoherent or unusable respectively, 3 means a plausible but incomplete contribution and 5 means distinct, fully supported or directly useful. Resolve disagreements blind to variant.
- Benchmark service overhead at 1, 10 and 50 concurrent clients over 1,000 matched read calls after warmup. Record hardware, graph size, cold start, peak memory and p95 added latency. Test 1k, 10k and 100k placements with bounded average degree. Track layout rebuild time separately. Replace full recomputation only after profiling and require equivalence to the reference implementation on randomized small graphs.

**Remaining evidence.** Host-specific compatibility, usefulness, latency, memory pressure and human ratings require real measurements. The controlled replay establishes mechanics only. Passing it cannot authorize unattended deployment.


### 12 · Current implementation boundary

Milestone 2 adds versioned snapshots, deterministic 3D relaxation, seed selection, merged wavefronts, a typed evaluator contract and an initial SQLite journal. See the [prototype guide](Prototype.md) for verified commands and limits. The [project update](../README.md) lists the next steps. Earlier sections describe the target architecture. The [local worker](Local-Evaluation.md) implements an experimental Ollama evaluator, semantic comparison, durable reservations and an opt-in scheduler. The [integration preview](Host-Integration.md) adds a standalone service, two host SDKs and a companion. Its gateway transparently relays a single stdio stream with best-effort activity signalling. Separate MCP sessions, raw observation capture, remote transports and multi-server routing are outside this preview.
