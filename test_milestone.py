import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from unittest.mock import patch

from demo import NODES, LINKS, allow_fixture as allow
from memory import Memory
from cognition import Decision, generate, seeds
from thought_layer import Web, Node, Link


class FixtureEvaluator:
    def consider(self, request):
        ids = tuple(f.id for f in request.facts)
        if not request.notes:
            return Decision("Observe the restart constraint.", ids)
        return Decision("Shared capacity.", ids, "Stagger retries?", "Requires testing.")


class Milestone(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name) / "memory.json"
        self.memory = Memory(NODES, LINKS)
        self.web = self.memory.view(layout=True)

    def test_roundtrip(self):
        m = replace(self.memory, deny_ids=("build",), deny_concepts=("secret",))
        m.save(self.file)
        self.assertEqual(m, Memory.load(self.file))
        with patch("memory.os.replace", side_effect=OSError):
            with self.assertRaises(OSError):
                self.memory.save(self.file)
        self.assertEqual(m, Memory.load(self.file))
        self.assertEqual(list(self.file.parent.iterdir()), [self.file])

    def test_invalid(self):
        self.memory.save(self.file)
        obj = json.loads(self.file.read_text())
        for data in [json.dumps(dict(obj, version=True)), '{"version":1,"version":1}',
                     json.dumps(dict(obj, deny_ids=None)), json.dumps(dict(obj, nodes=[]))]:
            self.file.write_text(data)
            with self.assertRaises(ValueError):
                Memory.load(self.file)

    def test_layout(self):
        self.assertEqual(self.web.nodes, Memory(NODES[::-1], LINKS[::-1]).view(layout=True).nodes)
        self.assertEqual(Memory(NODES[:2], LINKS[:1]).view(layout=True).nodes,
                         Memory(NODES, LINKS, ("build",)).view(layout=True).nodes)

    def test_seeds(self):
        self.assertEqual(seeds(self.web, allow, Random(1), prior="unknown"), ())
        pair = seeds(self.web, allow, Random(1), count=2)
        self.assertEqual(len(set(pair)), 2)
        hits = sum(seeds(self.web, allow, Random(i), prior="kiln")[0] == "cooldown"
                   for i in range(2000))
        self.assertAlmostEqual(hits / 2000, 0.775, delta=0.04)

    def test_pipeline(self):
        self.memory.save(self.file)
        graph = Memory.load(self.file).view(layout=True)
        result = generate(graph, allow, FixtureEvaluator(), seed=17, focus="kiln")
        self.assertEqual(result[-1].candidate, "Stagger retries?")
        self.assertEqual(len(result), 2)

    def test_invalid_evidence(self):
        class Bad:
            def consider(self, request):
                return Decision("n", ("invented",))
        with self.assertRaises(ValueError):
            generate(self.web, allow, Bad(), seed=0, focus="kiln")

    def test_two_fronts(self):
        graph = Web([Node(k, k, None, (i, 0, 0)) for i, k in enumerate("abcd")],
                    [Link("a", "b", "1"), Link("c", "d", "2")])
        with patch("cognition.seeds", return_value=("a", "c")):
            observed = {generate(graph, allow, FixtureEvaluator(), seed=i, count=2)[0].evidence
                        for i in range(100)}
        self.assertEqual(observed, {("a", "b"), ("c", "d")})

    def test_deep_json(self):
        graph = Memory(tuple(Node(str(i), "topic", str(i-1) if i else None,
                                  (0, 0, i), text="温度") for i in range(1500)), ())
        graph.save(self.file)
        self.assertEqual(graph, Memory.load(self.file))

    def test_revoke(self):
        revoked = False

        class Revoker:
            def consider(self, request):
                nonlocal revoked
                revoked = True
                return Decision("note", ("kiln", "cooldown"), "question", "maybe")

        def guard(path):
            return not (revoked and path == ("kiln",))

        self.assertEqual(generate(self.web, guard, Revoker(), seed=1, focus="kiln"), ())

    def test_layout_quality(self):
        from memory import layout_error, nested_view
        self.assertLess(layout_error(self.web), layout_error(self.memory.view()))
        scoped = Memory(NODES, LINKS, ("build",)).view(layout=True)
        data = nested_view(scoped)
        self.assertEqual(data["cells"][0]["children"][0]["id"], "cooldown")
        self.assertNotIn("retries", json.dumps(data))

    def test_cold_start(self):
        nodes = Memory(NODES, LINKS, ("build",)).view(layout=True)
        def draw(i):
            return seeds(nodes, allow, Random(i), visits={"kiln": 99})[0]
        self.assertGreater(sum(draw(i) == "cooldown" for i in range(500)), 375)
        self.assertEqual(generate(Web([], []), allow, FixtureEvaluator(), seed=0), ())

    def test_shared_destination(self):
        web = Web([Node(k, k, None, (i, 0, 0)) for i, k in enumerate("abc")],
                  [Link("a", "c", "1"), Link("b", "c", "2")])
        self.assertEqual(web.wave([("a",), ("b",)], allow), {(("b",), "c"): 1.0})

    def test_journal(self):
        from local_demo import run
        from journal import Journal
        directory = self.file.parent
        self.assertEqual(run(directory), run(directory))
        lines = (directory / "notes.jsonl").read_text().splitlines()
        self.assertEqual([json.loads(line)["cycle"] for line in lines], [1, 2])
        with self.assertRaises(ValueError):
            Journal(directory).append("demo", 1, "conflict")

    def test_journal_failure(self):
        from local_demo import run
        with patch("journal.Path.replace", side_effect=OSError):
            with self.assertRaises(OSError):
                run(self.file.parent)
        self.assertTrue(run(self.file.parent)[-1].candidate)
