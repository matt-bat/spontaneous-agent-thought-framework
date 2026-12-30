# Explore memory and connect gateway observations

## Offline atlas

The standalone HTML runs entirely in the browser. Open it directly. No web server, model or network is needed. Drag to orbit, use the wheel or zoom controls, or focus the canvas and use arrows and +/−. Choose a node from the list to inspect its containment depth, recall and eligible next destinations. Send pulse draws from the same one-hop probabilities as the Python engine. Each draw starts fresh, so the short trail can reverse. It illustrates traversal without calling a model. Reduced-motion preferences disable the animated pulse.

The example graph has 30 illustrative placements in six topics. The Benchmark tab uses the separate six-node experiment. Its fixed 3D view is a shared visual reference even for nonspatial methods. Switch method while keeping the same starting node and seed. Stars mark draws in which methods disagreed. A paired draw replays a saved model decision, not a fresh inference. The [benchmark report](Benchmark.md) explains the limitations.

~~~sh
python memory_viewer.py atlas.html --pilot docs/revised.jsonl --baseline docs/pilot.jsonl --paired docs/paired.jsonl --review docs/pair-review.csv
python memory_viewer.py private.html --snapshot my-memory.json
~~~

An export embeds visible identifiers, concept names, edges and coordinates. The private snapshot command excludes fact text by default. Only use --include-text for an authorized local snapshot. Hidden placements and their descendants are filtered before layout. The viewer supports up to 1,000 placements. Exports are independent files. Revocation cannot recall a copy already saved.

## Service atlas

Start a dedicated service using the [integration guide](Host-Integration.md) and add --allow-atlas. The authenticated GET /v1/atlas route is otherwise disabled. From a shell with the same token and port, run:

~~~sh
python memory_viewer.py service-view.html --service
~~~

The service returns a point-in-time graph with current approved observations, feedback-adjusted recall and a recomputed layout. Text is excluded, but IDs and labels can still be sensitive. The layout can differ from live traversal coordinates. The service limit is 256 placements and approximately 1 MB. Re-export to a new file for a refreshed view. This is not a continuous stream.

## Opt-in MCP capture

The default gateway forwards one stdio connection and sends only empty activity events. For curated capture pass --rules and the absolute path of an operator-owned JSON file before the separator:

~~~text
python thought_gateway.py --rules /absolute/path/rules.json -- /absolute/path/server-executable
~~~

Start from [the example](gateway-rules.example.json). It matches the exact tool name queue_status and a successful result whose structuredContent.state equals the string saturated. The observer submits a fixed sentence linked to the existing retries placement. It sends the configured tool name as the source label. Arguments, raw result text, unknown fields and remote instructions are never interpolated. The service token stays out of the downstream environment.

Use only statements justified by a result and stable enough for memory. Identical tool, target and sentence combinations share one idempotency key. This stores a single observation, not a time series. Errors, missing mappings, cancellation and responses after the 120-second window produce no new entries. The correlator holds up to 256 pending IDs. Activity and observation signals use a bounded 32-entry queue. If unavailable or saturated the observer can drop events. Forwarding does not depend on capture success and never retries a tool.

Use an absolute executable path and one trusted downstream service per relay. Remote HTTP transport and multi-server aggregation are still out of scope. To disable capture remove --rules and restart the relay. Existing observations persist. Use the host SDK to forget a known observation ID when required.
