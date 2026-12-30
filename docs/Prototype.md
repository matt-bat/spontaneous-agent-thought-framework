# Local prototype — milestone 2

Use Python 3.12 and the standard library. From the project directory run:

    python -B -m unittest
    python -B local_demo.py

The demo creates a temporary snapshot, calculates scoped geometry, uses a scripted evaluator, prints two journal notes and a question, then removes its temporary files. The fixed focus makes this demonstration repeatable. Omit focus in cognition.generate and supply a seed for probabilistic starts. count=2 merges two fronts. The returned candidate is unverified and advisory.

## Interfaces

- memory.Memory(nodes, links, deny_ids, deny_concepts) takes tuples. save(path) atomically replaces a private version-1 JSON source snapshot including blocked data. Keep it in a trusted directory. load(path) validates the parent forest and links. Parent IDs support deep trees. view(layout=True) filters first, then computes positions. nested_view on that scoped result is for display only.
- cognition.Evaluator.consider receives ordered Fact IDs, text and previous notes. Return a Decision with supporting IDs from this request. A candidate needs at least two distinct references and uncertainty. Supply trusted callbacks only. Guards must enforce whole-path policy. Snapshot policy changes require rebuilding the view. No live revocation service exists yet.
- journal.Journal(directory).append(run, cycle, approved_note) stores approved synthetic notes only. Use a distinct run ID per attempt. Retry the same entry after export failure to rebuild notes.jsonl from committed SQLite records. Record callbacks must redact live content before persistence. No automatic retention, encryption or redaction is provided.

## Scope

The original plan describes future goals. The optional [local worker](Local-Evaluation.md) adds live evaluation and scheduling. The [host service](Host-Integration.md) supports Python, JavaScript and local MCP connections. Geometry is a deterministic spring approximation without collision constraints. Live publication still requires semantic validation, budget enforcement and transactional policy checks. Local journal export rewrites the complete file on every append. Use small synthetic fixtures.
