import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

from live_demo import fixture
from test_runtime import fake
from thought_layer import Node, Web
from worker import Halt, Limits, State, reinforced, run_once, schedule


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "private.sqlite3"
        self.now = 200
        self.state = State(self.path, lambda: self.now)
        self.web = fixture()
        self.allowed = lambda p: True
        self.initial = self.run_demo()
        self.key = self.initial["id"]

    def run_demo(self):
        return run_once(self.web, self.allowed, self.state, focus="cooldown", post=fake)

    def rate(self, value):
        self.state.rate(self.key, value, self.web, self.allowed)

    def test_reversible(self):
        self.rate("useful")
        self.rate("useful")
        self.state = State(self.path, lambda: self.now)
        def recall():
            rows = self.state.recent(self.web, self.allowed)
            return reinforced(self.web, rows).nodes["cooldown"].recall
        self.assertAlmostEqual(recall(), 0.55)
        self.rate("dismissed")
        self.assertAlmostEqual(recall(), 0.45)
        self.rate(None)
        self.assertEqual(recall(), 0.5)
        self.assertEqual(self.web.nodes["cooldown"].recall, 0.5)

    def test_graph_growth(self):
        links = [self.web.edges["cooldown"][0][2]]
        self.web = Web([*self.web.nodes.values(), Node("other", "other", None,
                                                        (0,0,1), text="Unrelated")], links)
        self.assertEqual(self.run_demo()["reason"], "duplicate")

    def test_changed_evidence(self):
        nodes = [replace(node, text="changed") for node in self.web.nodes.values()]
        changed = Web(nodes, [])
        self.assertFalse(self.state.recent(changed, self.allowed))

    def test_expiry_and_revocation(self):
        for deny in [lambda path: len(path) == 1, lambda path: "cooldown" not in path]:
            self.assertEqual(self.state.recent(self.web, deny), [])
            with self.assertRaises(LookupError):
                self.state.rate(self.key, "useful", self.web, deny)
        self.now += 604801
        self.assertFalse(self.state.recent(self.web, self.allowed))

    def test_exhausted_scheduler(self):
        events = []
        stop = Event()
        with patch.object(stop, "wait", side_effect=lambda seconds: stop.set()) as wait:
            schedule(self.state, self.fail, lambda: 999, stop, events.append, enabled=True,
                     limits=Limits(daily=self.state.usage()), post=self.fail)
        self.assertEqual(events[0]["reason"], "daily limit")
        wait.assert_called_once_with(86200)

    def test_callback_exception_not_retried(self):
        calls = []
        def receive(event):
            calls.append(event)
            raise RuntimeError("host failed")
        with self.assertRaisesRegex(RuntimeError, "host failed"):
            schedule(self.state, lambda: (self.web, self.allowed), lambda: 999,
                     Event(), receive, enabled=True, post=fake)
        self.assertEqual(len(calls), 1)

    def test_resume_does_not_clear_live_lease(self):
        self.state.claim(Limits(), False)
        self.state.pause(False)
        with self.assertRaises(Halt):
            self.run_demo()

    def test_semantic_boundaries(self):
        from local_model import LocalEvaluator
        from worker import Budget
        budget = Budget(self.state, self.state.claim(Limits(), False), Limits(), Event())
        def embed(route, payload, timeout):
            return {"prompt_eval_count": 7, "embeddings": [[1, 0], [.65, .76]]}
        prior = LocalEvaluator(budget, ["observed earlier"], post=embed)
        self.assertFalse(prior.novel("Different wording"))
        self.assertEqual(prior.match, "uncertain")
        source = LocalEvaluator(budget, [], sources=["observed earlier"], post=embed)
        self.assertTrue(source.novel("Different wording"))
        self.assertIsNone(source.match)
        self.assertFalse(source.novel("OBSERVED   earlier"))
        self.assertEqual(source.match, "exact")
        self.assertEqual(budget.calls, 2)

    def test_negation_is_not_duplicate(self):
        from local_model import LocalEvaluator
        from worker import Budget
        budget = Budget(self.state, self.state.claim(Limits(), False), Limits(), Event())
        def embed(route, payload, timeout):
            return {"prompt_eval_count": 9, "embeddings": [[1,0],[1,0]]}
        model = LocalEvaluator(budget, ["Restart the server"], post=embed)
        self.assertFalse(model.novel("Do not restart the server"))
        self.assertEqual(model.match, "uncertain")

    def test_feedback_changes_real_selection_weights(self):
        self.rate("useful")
        other = Node("other", "other", None, (1,0,0), text="Control")
        from thought_layer import Link
        graph = Web([*self.web.nodes.values(), other],
                    [self.web.edges["cooldown"][0][2], Link("cooldown","other","independent")])
        def probability(view):
            return view.probabilities(["cooldown"], self.allowed)["retries"]
        updated = reinforced(graph, self.state.recent(graph, self.allowed))
        self.assertGreater(probability(updated), probability(graph))
