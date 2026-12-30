# Local evaluation and idle scheduling

Use Python 3.12 and a trusted local Ollama server listening on 127.0.0.1 port 11434. The Python code uses only the standard library. Use synthetic observations in a dedicated, private state directory. No credentials or remote endpoints are required.

~~~sh
ollama pull qwen2.5:1.5b
ollama pull all-minilm:22m
python -B -m unittest
python -B live_demo.py
python -B live_checks.py
~~~

Skip the pulls if both models are installed. Start Ollama before either live command. The offline suite uses doubles. The live demo tries the same starting point twice in a temporary database. The live checks exercise exact matches, paraphrases, negation and an unrelated control, then generate a proposal, persist a rating, test suppression after reopening, and simulate an idle host. Model outputs vary. An empty decision means nothing was accepted. Neither command installs a background service.

## Embedding in a host

Call worker.run_once with a filtered Web, a trusted guard over an ordered tuple of IDs, and a State pointing at a private SQLite file. The return value contains a decision or None, duplicate count, calls, reserved capacity and reported usage. Treat all generated text as untrusted. Never turn a proposal directly into an action. Keep one database per agent and permission boundary. Changing a policy requires pausing the worker, rebuilding the filtered graph and isolating or erasing obsolete history.

For autonomous operation, call worker.schedule in a dedicated host thread with enabled=True. Supply load_view returning (web, guard), idle_seconds returning elapsed seconds since the last host interaction, a threading.Event for stop and a fast on_result callback. Each eligible pass reloads the view. The host owns the thread and must signal stop and join it during shutdown. State.pause() revokes the lease, State.pause(False) resumes eligibility. Use trusted callbacks with bounded latency. Never reuse a database across tenants.

| Default | Effect |
|---|---|
| 900 seconds idle, 15 seconds between polls | Recheck host activity before work and delivery |
| 3,600 seconds cooldown | Starts at scheduled claim and survives restart, including provider failure |
| 90 seconds, 4 cycles, 8 model calls | Wall-clock, traversal and request limits for one attempt |
| 16,384 reserved tokens per run, 65,536 per UTC day | Debit 2,048 per generation and 512 per input to MiniLM before dispatch. Failed calls consume reservations. No refund. |
| 0.74 cosine cutoff | Reject exact normalized matches and close semantic neighbors. Pass threshold to tune. |

The ledger measures conservative context reservations, not billing or electricity. Limits are enforced by this worker only. An in-flight local inference may continue after the caller stops accepting results. Database records persist until the operator removes them. The live inbox is separate from the scripted journal. No encryption or automatic purge is provided.

## Evaluation boundaries

The embedding comparison covers populated authorized source texts plus up to 16 eligible questions among the last 256 indexed proposals from the preceding seven days. Adding an unrelated observation preserves history. A change to the ID, parent, concept or text of any cited fact invalidates its match. Older preview databases without evidence fingerprints keep their existing rows but exclude them from feedback and comparison. Comparisons use batches of up to eight references. Oversized prompts, incomplete coverage or exhausted reservations fail closed. Choose a small graph for these defaults. Model input includes the authorized text, IDs and prior cycle summaries. The worker has no tools.

Exact evidence matching and English word overlap catch some malformed or one-sided suggestions. They cannot establish factual grounding. The cutoff and ambiguity interval were tuned on a small synthetic example. Evaluate more paraphrases, negations, near misses and reordered inputs before adopting any threshold for real data. The earlier scripted demo is still available for deterministic replay.

[Ollama generation API](https://docs.ollama.com/api/generate) · [Embedding API](https://docs.ollama.com/api/embed)

## Run the synthetic agent during idle periods

Use a separate private SQLite file outside the repository. Start Ollama, then run the following in a terminal from the project directory. The worker stays in the foreground. Ctrl+C exits it.

~~~sh
python -B idle_demo.py ../thought-demo.sqlite3 watch --enable
~~~

This demo measures time since launch or the last explicit activity signal. It does not monitor your keyboard, mouse or other apps. A host should report activity whenever a new task arrives. From a second terminal in the same directory, use these commands as needed.

~~~sh
python -B idle_demo.py ../thought-demo.sqlite3 activity
python -B idle_demo.py ../thought-demo.sqlite3 list
python -B idle_demo.py ../thought-demo.sqlite3 pause
python -B idle_demo.py ../thought-demo.sqlite3 resume
python -B idle_demo.py ../thought-demo.sqlite3 rate --id PROPOSAL_ID --rating useful
~~~

Replace PROPOSAL_ID with an ID from list. The latest rating replaces earlier ratings. Useful and dismissed contribute +1 and -1 respectively. Duplicate and clear have no recall effect. Adjustments are 0.15 times the signed vote sum divided by two plus the number of rated proposals for that placement. Recall stays between zero and one. Feedback changes traversal weights in a temporary view. It does not update source facts, coordinates or model parameters. This synthetic graph has only one path, so the branch-selection test uses a third control node.

The worker reports accepted, abstained, halted or error. Check reason and match before interpreting an empty decision. The default similarity threshold is 0.74. For previous proposals, the interval from 0.62 to below 0.74 triggers abstention. For raw sources, shared vocabulary is expected and this intermediate band does not apply. Above the cutoff, differing English negation markers also cause abstention. These are heuristics, not a contradiction classifier. The reported similarity is the highest score encountered before the check stopped.

Budget exhaustion cannot authorize another call. A scheduled worker without enough daily capacity sleeps until the next UTC day. Individual failures consume the reserved capacity. Keep the SQLite file and the activity marker local. This demo neither installs a service nor activates at login.
