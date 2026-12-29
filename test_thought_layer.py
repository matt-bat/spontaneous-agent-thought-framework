import unittest
from dataclasses import replace
from demo import LINKS, NODES, allow_fixture, consider
from thought_layer import Web, Node, Link, length, replay


class ReplayTests(unittest.TestCase):
    def test_order(self):
        seen = []

        def record(path):
            seen.append(path)
            return consider(path)

        result = replay(Web(NODES, LINKS), "kiln", record, allow_fixture)
        self.assertEqual(seen, [("kiln", "cooldown"), ("kiln", "cooldown", "retries")])
        self.assertEqual(len(result[0]), 2)
        self.assertIn("stagger", result[1])

    def test_abstention(self):
        for web, guard, limit in [
            (Web(NODES, LINKS[:1]), allow_fixture, 6),
            (Web(NODES, LINKS, deny_ids=["build"]), allow_fixture, 6),
            (Web(NODES, LINKS), lambda p: "kiln" not in p or "retries" not in p, 6),
            (Web(NODES, LINKS), allow_fixture, 1),
        ]:
            self.assertEqual(replay(web, "kiln", consider, guard, cycles=limit),
                             ([consider(("kiln", "cooldown"))[0]], None))

    def test_denied_start_and_unavailable_guard(self):
        self.assertEqual(replay(Web(NODES, LINKS, deny_ids=["kiln"]),
                                "kiln", consider, allow_fixture), ([], None))
        self.assertEqual(replay(Web(NODES, LINKS), "kiln", consider,
                                lambda p: None), ([], None))

    def test_concept_and_placement(self):
        nodes = NODES + (Node("other", "retries", "kiln", (0, 1, 1)),)
        local = Web(nodes, LINKS, deny_ids=["outage"])
        self.assertIn("other", local.nodes)
        self.assertNotIn("retries", local.nodes)
        global_web = Web(nodes, LINKS, deny_concepts=["retries"])
        self.assertFalse({"other", "retries"} & global_web.nodes.keys())

    def test_deep(self):
        nodes = [Node(str(i), "x", str(i-1) if i else None, (0, 0, i))
                 for i in reversed(range(1500))]
        self.assertEqual(len(Web(nodes, [], deny_ids=["100"]).nodes), 100)

    def test_invalid(self):
        for nodes, links in [
            (NODES * 2, LINKS), (NODES, LINKS * 2),
            (NODES, [Link("missing", "kiln", "bad")]),
            (NODES, [Link("kiln", "kiln", "bad")]),
            ([replace(NODES[0], parent="kiln")], []),
            ([replace(NODES[0], recall=float("nan"))], []),
            ([replace(NODES[0], xyz=(0, 0, float("inf")))], []),
        ]:
            with self.assertRaises(ValueError):
                Web(nodes, links)

    def test_counts(self):
        nodes = [Node(k, k, None, (0, 0, 0)) for k in "abc"]
        links = [Link(a, b, a+b+str(i)) for a, b, n in
                 [("a", "b", 1), ("a", "c", 3), ("b", "c", 5)] for i in range(n)]
        web = Web(nodes, links)
        for s, expected in zip(web.sim.values(), [9, 6, 3], strict=True):
            self.assertAlmostEqual(length(s, 0.5), expected)
        self.assertEqual(Web(nodes, links[:1]).sim[("a", "b")], 1)
        self.assertEqual(Web(nodes[:2], links[:1]).sim[("a", "b")], 0.5)

    def test_wave_and_scope(self):
        nodes = [Node(str(i), str(i), None, (0, 0, i)) for i in [0, 1, 3, 4, 13]]
        links = [Link("0", n.id, n.id) for n in nodes[1:]]
        def probs(web):
            return web.probabilities(["0"], allow_fixture)
        p = probs(Web(nodes, links))
        self.assertEqual(set(p), {"1", "3"})
        self.assertGreater(p["1"], p["3"])
        self.assertAlmostEqual(sum(p.values()), 1)
        self.assertEqual(p, probs(Web(nodes[::-1], links[::-1])))
        self.assertEqual(p, probs(Web(nodes + [Node("x", "x", None, (0, 0, 0))],
                                      links + [Link("0", "x", str(i+20)) for i in range(20)],
                                      deny_ids=["x"])))
        self.assertEqual(probs(Web(nodes, links[-1:])), {})

    def test_draws(self):
        nodes = NODES + (Node("extra", "extra", "kiln", (1, 1, 0), 0.1),)
        web = Web(nodes, LINKS + (Link("kiln", "extra", "e"),))
        p = web.probabilities(["kiln"], allow_fixture)
        def draw(seed):
            return replay(web, "kiln", lambda path: (path[-1], None),
                          allow_fixture, seed=seed, cycles=1)[0][0]
        self.assertEqual(draw(42), draw(42))
        observed = sum(draw(i) == "extra" for i in range(3000)) / 3000
        self.assertAlmostEqual(observed, p["extra"], delta=0.035)
