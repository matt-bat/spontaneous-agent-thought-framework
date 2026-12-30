import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from adaptive_wave import AdaptiveWeb, Profile, prepare, TUNED
from host_runtime import Runtime, Fault
from live_demo import fixture as example
from memory import Memory
from thought_layer import Web, Node, Link
from wave_cross import index_data, indexed, redact_topics
from wave_fixtures import fixture
from wave_study import allow


class MockEmbed:
    def call(self, route, body, debit):
        assert route=="embed" and debit==512*len(body["input"])
        return {"embeddings":[[1.,.5] for _ in body["input"]]}


class WaveTests(unittest.TestCase):
    def test_frozen(self):
        doc = Path(__file__).parent/"docs"/"frozen-wave.json"
        self.assertEqual(TUNED,Profile(**json.loads(doc.read_text())["hybrid"]))

    def test_degenerate(self):
        for nodes in [[],[Node("x","x",None,(0,0,0))]]:
            self.assertEqual(AdaptiveWeb(Web(nodes,[]),TUNED).probabilities(["x"],allow),{})
        g = AdaptiveWeb(example(),TUNED)
        self.assertEqual(g.probabilities(["cooldown"],allow),{"retries":1.})
        self.assertEqual(g.probabilities(["retries","cooldown"],allow),{})

    def test_scoped_geometry(self):
        g = example()
        nodes = [*g.nodes.values(),Node("blocked","blocked",None,(1,1,1)),
                 Node("child","child","blocked",(3,4,5))]
        links = [g.edges["cooldown"][0][2],Link("retries","child","hidden")]
        view = prepare(Web(nodes,links),lambda p:"blocked" not in p,"adaptive")
        self.assertEqual(view.nodes,prepare(g,allow,"adaptive").nodes)
        self.assertFalse(view.probabilities(["cooldown"],lambda p:False))

    def test_stable_order(self):
        graph,_ = fixture("sparse",125)
        edges = [e for a in graph.nodes for b,_,e in graph.edges.get(a,()) if a<b]
        reverse = Web(list(graph.nodes.values())[::-1],edges[::-1])
        a,b = [AdaptiveWeb(g,TUNED) for g in (graph,reverse)]
        self.assertEqual(a.nodes,b.nodes)
        for k in a.nodes:
            p = a.probabilities([k],allow)
            self.assertEqual(p,b.probabilities([k],allow))
            if p:
                self.assertAlmostEqual(sum(p.values()),1.)
                self.assertGreaterEqual(min(p.values()),.05/len(p))

    def test_seen(self):
        nodes = [Node(k,k,None,(0,0,0)) for k in "abcd"]
        g = AdaptiveWeb(Web(nodes,[Link("c",k,k) for k in "abd"]),TUNED)
        self.assertEqual(g.probabilities(list("abc"),allow),{"d":1.})
        self.assertEqual(g.probabilities(list("abc"),lambda path:"d" not in path),{"a":1.})

    def test_index_safety(self):
        graph = example()
        data = index_data(graph,MockEmbed())
        self.assertNotIn("staggers",json.dumps(data))
        self.assertEqual(indexed(graph,data).probabilities(["cooldown"],allow),{"retries":1.})
        altered = Web([replace(n,text="changed") for n in graph.nodes.values()],
                      [graph.edges["retries"][0][2]])
        with self.assertRaises(ValueError):
            indexed(altered,data)
        with self.assertRaises(ValueError):
            prepare(graph,lambda p:"retries" not in p,"cross",data)
        with self.assertRaises(ValueError):
            indexed(graph,dict(data,scores=[]))

    def test_cross_static_service(self):
        graph = example()
        with tempfile.TemporaryDirectory() as d:
            rt = Runtime(Path(d)/"runtime.db",graph,wave_mode="cross",
                         wave_index=index_data(graph,MockEmbed()),allow_atlas=True)
            self.assertEqual(len(rt.atlas()["edges"]),1)
            with self.assertRaises(Fault):
                rt.observe("k","test","cooldown","test")
            rt.close()

    def test_repeated_subject_only(self):
        texts = {"a":"A server saves work.","b":"The server queues work.","c":"A train waits."}
        self.assertEqual(redact_topics(texts),{"a":"saves work.","b":"queues work.","c":texts["c"]})

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Profile(3,float("nan"),1)
        with self.assertRaises(ValueError):
            prepare(example(),allow,"invalid")
