import json
import tempfile
import unittest
from pathlib import Path
from threading import Event

from live_demo import fixture
from worker import State, Limits, Halt, run_once, schedule, Budget
from local_model import LocalEvaluator


def fake(route, payload, timeout):
    if route == "embed":
        return {"prompt_eval_count": 5, "embeddings": [[1, 0]] +
                [[0, 1] for _ in payload["input"][1:]]}
    obj = dict(note="Capacity", evidence=payload["format"]["properties"]["evidence"]["items"]["enum"],
               candidate="Would kiln timing lower server load?",
               uncertainty="Unknown", contradiction=False)
    return dict(prompt_eval_count=12, eval_count=45, done=True, done_reason="stop",
                response=json.dumps(obj))


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "state.db"
        self.now = 100
        self.state = State(self.path, lambda: self.now)
        self.web = fixture()
        self.allow = lambda p: True

    def attempt(self, post=fake, **kw):
        return run_once(self.web, self.allow, self.state, post=post, focus="cooldown", **kw)

    def count(self):
        with self.state.write() as db:
            return db.execute("SELECT count(*) FROM inbox").fetchone()[0]

    def test_restart(self):
        self.assertIsNotNone(self.attempt()["decision"])
        self.state = State(self.path, lambda: self.now)
        self.assertEqual(self.attempt()["duplicates"], 1)
        self.assertEqual(self.count(), 1)

    def test_paraphrase(self):
        def similar(route, data, timeout):
            result = fake(route, data, timeout)
            if route == "embed":
                result["embeddings"][1] = [0.99, 0.01]
            return result
        self.assertEqual(self.attempt(similar)["duplicates"], 1)
        self.assertEqual(self.count(), 0)

    def test_embedding_failure(self):
        for vector in [[0, 0], [float("nan"), 0], [1]]:
            def broken(route, data, timeout):
                result = fake(route, data, timeout)
                if route == "embed":
                    result["embeddings"][1] = vector
                return result
            with self.assertRaises(ValueError):
                self.attempt(broken)
        self.assertEqual(self.count(), 0)

    def test_daily_across_restart(self):
        limits = Limits(daily=2048)
        with self.assertRaisesRegex(Halt, "daily"):
            self.attempt(limits=limits)
        self.state = State(self.path, lambda: self.now)
        with self.assertRaisesRegex(Halt, "daily"):
            self.attempt(lambda *a: self.fail(), limits=limits)
        self.now += 86400
        self.assertIsNotNone(self.attempt()["decision"])

    def test_limits(self):
        for limits in [Limits(calls=1), Limits(tokens=3583)]:
            with self.assertRaises(Halt):
                self.attempt(limits=limits)
        self.assertEqual(self.count(), 0)

    def test_lease(self):
        first = self.state.claim(Limits(), False)
        with self.assertRaises(Halt):
            self.attempt()
        self.now += 100
        self.assertIsNotNone(self.attempt()["decision"])
        with self.assertRaises(Halt):
            Budget(self.state, first, Limits(), Event()).check()

    def test_expiry_pause_cancel(self):
        for reason in ("expire", "pause", "cancel"):
            stop = Event()
            def interrupt(*args):
                if reason == "expire":
                    self.now += 100
                elif reason == "pause":
                    self.state.pause()
                else:
                    stop.set()
                return fake(*args)
            with self.assertRaises(Halt):
                self.attempt(interrupt, stop=stop)
            self.state.pause(False)
        self.assertEqual(self.count(), 0)

    def test_idle(self):
        stop = Event()
        results = []
        def done(result):
            results.append(result)
            stop.set()
        schedule(self.state, self.fail, self.fail, stop, done)
        schedule(self.state, lambda: (self.web, self.allow), lambda: 1000, stop, done,
                 enabled=True, poll=0.01, post=fake)
        self.assertEqual(len(results), 1)
        with self.assertRaisesRegex(Halt, "cooling"):
            self.attempt(scheduled=True)

    def test_resume_activity(self):
        stop = Event()
        idle = [1000]
        def busy(*args):
            idle[0] = 0
            stop.set()
            return fake(*args)
        schedule(self.state, lambda: (self.web, self.allow), lambda: idle[0],
                 stop, self.fail, enabled=True, post=busy)
        self.assertEqual(self.count(), 0)

    def test_invalid_model(self):
        def bad(*args):
            data = fake(*args)
            data["response"] = data["response"].replace("retries", "unknown")
            return data
        with self.assertRaises(ValueError):
            self.attempt(bad)
        self.assertEqual(self.count(), 0)

    def test_activity_without_stop(self):
        stop = Event()
        idle = [1000]
        def busy(*args):
            idle[0] = 0
            return fake(*args)
        def measure():
            if not idle[0]:
                stop.set()
            return idle[0]
        schedule(self.state, lambda: (self.web, self.allow), measure,
                 stop, lambda r: stop.set(), enabled=True, post=busy)
        self.assertEqual(self.count(), 0)

    def test_pause_before_loading(self):
        self.state.pause()
        stop = Event()
        def measure():
            return 1000
        from unittest.mock import patch
        with patch.object(stop, "wait", side_effect=lambda seconds: stop.set()):
            schedule(self.state, self.fail, measure, stop, self.fail, enabled=True, post=fake)

    def test_unavailable(self):
        stop = Event()
        results = []
        def offline(*args):
            raise ConnectionRefusedError()
        def receive(result):
            results.append(result)
            stop.set()
        schedule(self.state, lambda: (self.web, self.allow), lambda: 1000,
                 stop, receive, enabled=True, post=offline)
        self.assertEqual(results, [{"status": "error", "reason": "ConnectionRefusedError"}])
        self.assertFalse(self.state.ready())
        self.assertEqual(self.count(), 0)

    def test_one_sided_question(self):
        def bad(*args):
            result = fake(*args)
            result["response"] = result["response"].replace("kiln timing", "extra server capacity")
            return result
        self.assertIsNone(self.attempt(bad)["decision"])
        self.assertEqual(self.count(), 0)

    def test_incomplete(self):
        def truncated(*args):
            result = fake(*args)
            result["done_reason"] = "length"
            return result
        with self.assertRaises(ValueError):
            self.attempt(truncated)
        self.assertEqual(self.count(), 0)

    def test_bad_usage(self):
        def excess(*args):
            result = fake(*args)
            result["eval_count"] = 3000
            return result
        with self.assertRaises(ValueError):
            self.attempt(excess)
        self.assertEqual(self.count(), 0)
