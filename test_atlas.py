import json
import tempfile
import unittest
from pathlib import Path
from gateway_rules import Tracker, load_rules
from memory import Memory
from memory_viewer import serialize, example, export, trials
from thought_layer import Node,Link
from paired_benchmark import distributions, report


class Rules(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.tracker = Tracker({"queue":{"related":"server","field":"state",
                              "values":{"busy":"Server is busy"}}},lambda:self.now)
        self.call = dict(jsonrpc="2.0",id=42,method="tools/call",params={
            "name":"queue","arguments":{"key":"private"}})
        self.reply = dict(jsonrpc="2.0",id=42,result={"structuredContent":{
            "state":"busy","private":"do not send"},"content":[{"text":"private"}]})

    def send(self,**changes):
        return self.tracker.request(json.dumps({**self.call,**changes}))

    def receive(self,**changes):
        return self.tracker.response(json.dumps({**self.reply,**changes}))

    def test_correlation(self):
        self.send()
        self.send(id="42")
        self.assertIsNone(self.receive(id=3))
        event = self.receive(id="42")
        self.assertEqual(event,self.receive())
        self.assertIsNone(self.receive())
        self.assertNotIn("private",json.dumps(event))
        self.assertEqual(event["text"],"Server is busy")

    def test_denied(self):
        self.send(params={"name":"other"})
        self.assertIsNone(self.receive())
        self.send()
        self.assertIsNone(self.receive(error={"code":-1}))
        self.send()
        self.assertIsNone(self.receive(result={**self.reply["result"],"isError":True}))
        for value in ["BUSY","unknown", {},None]:
            self.send()
            self.assertIsNone(self.receive(result={"structuredContent":{"state":value}}))

    def test_expiry_duplicate_and_cancel(self):
        self.send()
        self.send()
        self.assertIsNone(self.receive())
        self.send()
        self.tracker.request(json.dumps(dict(jsonrpc="2.0",method="notifications/cancelled",
                                            params={"requestId":42})))
        self.assertIsNone(self.receive())
        self.send()
        self.now = 120
        self.assertIsNone(self.receive())

    def test_bounds(self):
        for i in range(300):
            self.send(id=i)
        self.assertEqual(len(self.tracker.pending),256)
        self.assertIsNone(self.receive(id=299))

    def test_rules(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"rules.json"
            for value in ['{}','{"a":{},"a":{}}','{"x":{"values":[]}}']:
                path.write_text(value)
                with self.assertRaises(ValueError):
                    load_rules(path)


class Atlas(unittest.TestCase):
    def test_export_scoped(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)/"snapshot.json"
            dst = Path(d)/"atlas.html"
            Memory((Node("a","</script><script>bad()",None,(0,0,0),text="private"),
                    Node("b","secret-name",None,(2,0,0))),
                   (Link("a","b","source"),),deny_ids=("b",)).save(src)
            export(dst,src)
            text = dst.read_text(encoding="utf8")
            self.assertNotIn("secret-name",text)
            self.assertNotIn("private",text)
            self.assertNotIn("<script>bad()",text)
            self.assertNotIn("__MEMORY_DATA__",text)

    def test_probabilities(self):
        web = example()
        for node in serialize(web)["nodes"]:
            self.assertEqual(dict(node["weights"]),web.probabilities([node["id"]],lambda p:True))

    def test_paired(self):
        dist = distributions()
        rows = [dict(facts=[k,t],accepted=True,tokens=1)
                for k,links in dist["uniform"].items() for t in links]
        metrics = report(rows)
        self.assertGreater(metrics["wave_vs_weighted"],0)
        self.assertAlmostEqual(metrics["wave"]["expected_acceptance"],1)
        with self.assertRaises(ValueError):
            report(rows[:-1])

    def test_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"trial.jsonl"
            path.write_text("")
            with self.assertRaises(ValueError):
                trials(path)

    def test_review_bound_to_question(self):
        from paired_benchmark import attach_review
        root = Path(__file__).parent/"docs"
        rows = [json.loads(line) for line in (root/"paired.jsonl").read_text().splitlines()]
        attach_review(rows,root/"pair-review.csv")
        self.assertEqual(sum(r["useful"] for r in rows),1)
        next(r for r in rows if r["accepted"])["question"] = "Changed question?"
        with self.assertRaises(ValueError):
            attach_review(rows,root/"pair-review.csv")
