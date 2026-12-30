import unittest
from unittest.mock import Mock
from cognition import Fact, Request
from discovery import DiscoveryEvaluator, bridge
from discovery_cases import CASES
from conceptual import mechanisms


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.a="Coaches record rehearsals to improve timing."
        self.b="Speakers frequently miss timing cues during lectures."
        self.p=dict(principle="Record practice for review",
                    question="Would recording lectures reduce missed timing cues for speakers?",
                    metric="Missed cues per lecture")
        self.req=Request((Fact("a",self.a),Fact("b",self.b)),())

    def test_new_action(self):
        self.assertFalse(mechanisms(self.a))
        model=DiscoveryEvaluator(Mock(),[],sources=[self.a,self.b])
        model.ask=Mock(return_value=self.p)
        decision=model.consider(self.req)
        self.assertEqual(decision.candidate,self.p["question"])
        self.assertEqual(decision.note,self.p["principle"])
        self.assertEqual(decision.evidence,("a","b"))

    def test_control(self):
        self.assertFalse(any(mechanisms(a) for a,b,*_ in CASES))
        self.assertEqual(bridge(self.a,"Already "+self.b,self.p,()),"existing_practice")
        self.assertEqual(bridge(self.a,self.b,self.p,["Record speakers during lectures."]),"known_application")
        self.assertEqual(bridge(self.a,self.b,dict(self.p,question="Would recording improve sales?"),()),"target_evidence")

    def test_exact_and_negation(self):
        model=DiscoveryEvaluator(Mock(),[self.p["question"]])
        model.ask=Mock(return_value=self.p)
        self.assertIsNone(model.consider(self.req).candidate)
        self.assertEqual(model.reason,"exact")
        self.assertIsNone(model.consider(Request((Fact("a",self.a),Fact("b","Never record lectures.")),())).candidate)
        model.ask.assert_called_once()

    def test_prior_similarity(self):
        model=DiscoveryEvaluator(Mock(),["Previous proposal"],sources=[self.a,self.b,"Separate fact"])
        model.ask=Mock(return_value=self.p)
        model.novel=Mock(return_value=False)
        self.assertIsNone(model.consider(self.req).candidate)
        model.novel.assert_called_once_with(self.p["question"],comparison=("Previous proposal","Separate fact"))



    def test_revised_bridge(self):
        from discovery import flexible_bridge
        p=dict(principle="Heat recovery",question="Would using a heat exchanger to recover heat from wastewater in laundries improve energy efficiency?")
        self.assertIsNone(flexible_bridge(*CASES[3],p,()))
        self.assertIsNotNone(flexible_bridge(self.a,self.b,dict(self.p,question="Would recording improve sales?"),()))

    def test_independent_of_fixed_dictionary(self):
        from discovery_repeat import CASES as new
        self.assertFalse(any(mechanisms(a) for a,b,*_ in new))
        with unittest.mock.patch("conceptual.PATTERNS",{}):
            self.assertIsNone(bridge(self.a,self.b,self.p,()))

    def test_replay_all_recorded_screens(self):
        import json
        from pathlib import Path
        from discovery_repeat import CASES as repeat
        for prefix,cases in [("",CASES),("replication-",repeat)]:
            log=Path(__file__).parent/"docs"/("discovery-"+prefix+"discover.jsonl")
            rows=list(map(json.loads,log.read_text(encoding="utf8").splitlines()))
            self.assertEqual(sorted(r["id"] for r in rows),list(range(len(cases))))
            for row in rows:
                a,b,*past=cases[row["id"]]
                if "C" in row["accepted"]:
                    self.assertEqual(bridge(a,b,row,past) is None,"D" in row["accepted"])
                    if not past:
                        m=DiscoveryEvaluator(Mock(),[],sources=[a,b])
                        m.ask=Mock(return_value={k:row[k] for k in ("principle","metric","question")})
                        d=m.consider(Request((Fact("a",a),Fact("b",b)),()))
                        self.assertEqual(d.candidate,row["question"] if "D" in row["accepted"] else None)
