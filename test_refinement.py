import json
import unittest
from unittest.mock import patch
from cognition import Decision, Fact, Request
from local_model import LocalEvaluator
from transfer import TransferEvaluator
from refinement import confidence, relation, supported

class RefinementTests(unittest.TestCase):
    def setUp(self):
        self.request = Request((Fact("a","Shops stagger arrivals to reduce queues."),
                                Fact("b","Museum visitors arrive together causing crowding.")),())
        self.model = TransferEvaluator(None,[])
        self.good = Decision("timing",("a","b"),
            "Could Museum visitors apply Shops' approach by staggering arrivals to reduce crowding?",
            "Compare peak crowding")
        self.bad = Decision("wrong",("a","b"),"Could shops cause museum crowding?","counts")

    def test_revise_once(self):
        with patch.object(LocalEvaluator,"consider",side_effect=[self.bad,self.good]) as fn:
            self.assertEqual(self.model.consider(self.request),self.good)
            self.assertEqual(fn.call_count,2)
            self.assertIsNone(self.model.arms["B"])
            self.assertIsNone(self.model.revision)

    def test_fail_closed(self):
        for rejected in [Decision("conflict",("a","b"),contradiction=True),self.bad]:
            with patch.object(LocalEvaluator,"consider",side_effect=[rejected,self.bad]) as fn:
                self.assertIsNone(self.model.consider(self.request).candidate)
                self.assertEqual(fn.call_count,1 if rejected.contradiction else 2)
        with patch.object(LocalEvaluator,"consider",side_effect=[self.bad,TimeoutError]):
            with self.assertRaises(TimeoutError):
                self.model.consider(self.request)
            self.assertIsNone(self.model.revision)

    def test_unsupported(self):
        self.assertIsNone(relation("Never stagger requests","People arrive together"))
        self.assertIsNone(relation("Rotate tools","Plants grow in shade"))
        rule=relation("Rotate tools","Uneven wear on wheels")
        self.assertFalse(supported("Could wear be caused by rotating wheels?",rule,"Uneven wear on wheels"))

    def test_calibration(self):
        from pathlib import Path
        root=Path(__file__).parent/"docs"
        ratings=json.loads((root/"controller-review.json").read_text())
        buckets={}
        for line in (root/"controller-live.jsonl").read_text().splitlines():
            r=json.loads(line)
            if r["accepted"]:
                buckets.setdefault(confidence(r["question"]),[]).append(
                    ratings[" ".join(r["facts"])]==[2,2])
        self.assertEqual(len(buckets),2)
        for score,labels in buckets.items():
            self.assertEqual(score,(1+sum(labels))/(2+len(labels)))


    def test_validation_only(self):
        from refinement import RelationshipEvaluator
        model=RelationshipEvaluator(None,[])
        with patch.object(LocalEvaluator,"consider",return_value=self.bad) as fn:
            self.assertIsNone(model.consider(self.request).candidate)
            self.assertEqual(fn.call_count,1)

    def test_malformed_revision(self):
        from structured import StructuredEvaluator
        model=StructuredEvaluator(None,[])
        with patch.object(model,"call",return_value={"done":False}):
            with self.assertRaises(ValueError):
                model.revise(self.request)
