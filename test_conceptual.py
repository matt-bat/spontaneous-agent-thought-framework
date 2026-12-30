import json
import unittest
from pathlib import Path
from unittest.mock import Mock
from cognition import Request, Fact
from conceptual import ConceptEvaluator, application, mechanisms
from concept_cases import CASES


class ConceptTests(unittest.TestCase):
    def setUp(self):
        self.source,self.target=CASES[0]
        self.question="Would a verification list prevent photographers forgetting batteries in camera bags?"
        self.budget=Mock(reported=0)

    def test_paraphrased_action(self):
        self.assertEqual(application(self.question,self.source,self.target,()),"verify")
        self.assertTrue(mechanisms("offset start times") & mechanisms("staggered departures"))
        self.assertIsNone(application("Could photographers stop forgetting batteries in camera bags?",
                                      self.source,self.target,()))

    def test_prior_and_existing_use(self):
        prior="Could photographers avoid forgetting camera batteries with a checklist?"
        self.assertIsNone(application(self.question,self.source,self.target,[prior]))
        self.assertIsNone(application(self.question,self.source,self.target+" They use a checklist.",()))
        self.assertEqual(application(self.question,self.source,self.target,
                        ["Could librarians use a checklist to organize shelves?"]),"verify")

    def test_uncited_and_previous_remain_screened(self):
        other="Other fact."
        post=Mock(return_value={"embeddings":[[1,0],[1,0],[0,1]],"prompt_eval_count":15})
        m=ConceptEvaluator(self.budget,[self.source],sources=[self.source,self.target,other],post=post)
        self.assertFalse(m.accept(self.question,self.source,self.target))
        self.assertEqual(post.call_args.args[1]["input"],[self.question,self.source,other])
        self.assertEqual(m.match,"semantic")

    def test_negation_and_empty(self):
        post=Mock()
        m=ConceptEvaluator(self.budget,[],post=post)
        result=m.consider(Request((Fact("s",self.source),Fact("t","Do not change the checklist.")),()))
        self.assertIsNone(result.candidate)
        post.assert_not_called()

    def test_replay_generation(self):
        from concept_replication import CASES as repeat
        for filename,cases in (("concept-live",CASES),("concept-replication",repeat)):
            log=Path(__file__).parent/"docs"/(filename+".jsonl")
            rows=list(map(json.loads,log.read_text(encoding="utf8").splitlines()))
            self.assertEqual(sorted(r["id"] for r in rows),list(range(len(cases))))
            for r in rows:
                a,b,*history=cases[r["id"]]
                m=ConceptEvaluator(self.budget,history,sources=[a,b])
                m.propose=Mock(return_value=dict(question=r["question"],metric=r["metric"]))
                # Replay without prior cases. The separate prior test supplies fixed vectors.
                if history:
                    continue
                d=m.consider(Request((Fact("a",a),Fact("b",b)),()))
                self.assertEqual(d.candidate,r["question"] if "C" in r["accepted"] else None)
                if d.candidate:
                    self.assertEqual(d.evidence,("a","b"))
                    self.assertEqual(d.uncertainty,r["metric"])
