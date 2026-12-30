import json
import unittest
from unittest.mock import Mock, patch
from cognition import Fact, Request, generate
from semantic import TransferTest, anchored
from thought_layer import Node, Link, Web


SOURCE="Teams use checklists to avoid omissions."
TARGET="Movers forget items when loading trucks."
ROLES=dict(action="use checklists",principle="Verify each required item.",problem="forget items")
PROPOSAL=dict(question="Would checklists reduce the items movers forget?",metric="Forgotten items per trip")


def response(data):
    return dict(response=json.dumps(data),done=True,done_reason="stop",
                prompt_eval_count=30,eval_count=15)


class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.request=Request((Fact("a",SOURCE),Fact("b",TARGET)),())
        self.budget=Mock(reported=0)
        self.post=Mock(side_effect=[response(ROLES),response(PROPOSAL)])
        self.model=TransferTest(self.budget,[],post=self.post)

    def test_separation(self):
        result=self.model.consider(self.request)
        self.assertEqual(result.candidate,PROPOSAL["question"])
        self.assertEqual(result.evidence,("a","b"))
        self.assertNotIn(SOURCE,self.post.call_args_list[1].args[1]["prompt"])
        self.assertEqual(self.budget.reported,90)
        self.assertEqual(self.budget.reserve.call_count,2)

    def test_wrong_role(self):
        self.post.side_effect=[response(dict(ROLES,action="forget items"))]
        self.assertIsNone(self.model.consider(self.request).candidate)
        self.assertEqual(self.post.call_count,1)
        self.assertFalse(anchored("list","checklist"))

    def test_duplicate_and_missing_action(self):
        self.model.corpus=(PROPOSAL["question"],)
        self.assertIsNone(self.model.consider(self.request).candidate)
        self.assertEqual(self.model.duplicates,1)
        self.post.side_effect=[response(ROLES),response(dict(PROPOSAL,question="Would movers forget items?"))]
        self.model.corpus=()
        self.assertIsNone(self.model.consider(self.request).candidate)

    def test_denial_and_bad_schema(self):
        denied=Request((Fact("a",SOURCE),Fact("b","Do not change orders.")),())
        self.assertIsNone(self.model.consider(denied).candidate)
        self.post.assert_not_called()
        self.post.side_effect=[response(dict(ROLES,action=123))]
        with self.assertRaises(ValueError):
            self.model.consider(self.request)

    def test_permission_changes_between_passes(self):
        web=Web([Node("a","a",None,(0,0,0),text=SOURCE),
                 Node("b","b",None,(1,0,0),text=TARGET)],[Link("a","b","ab")])
        def guard(path):
            return len(path)==1 or self.post.call_count==0
        with self.assertRaisesRegex(ValueError,"permission"):
            generate(web,guard,self.model,seed=3,focus="a")
        self.assertEqual(self.post.call_count,1)
        self.assertIsNone(self.model.path_check)


    def test_unrelated_setting(self):
        from semantic import target_specific
        self.assertFalse(target_specific(
            "Would library patrols reduce search time for visitors?",
            "Airlines reserve seats for unexpected passengers.",
            "Shelters turn away unexpected visitors when beds fill up."))

    def test_direct_analogy(self):
        from semantic import AnalogyEvaluator
        self.post.side_effect=[response(dict(PROPOSAL,strategy="Use a checklist."))]
        model=AnalogyEvaluator(self.budget,[],post=self.post)
        self.assertEqual(model.consider(self.request).candidate,PROPOSAL["question"])
        self.assertEqual(self.budget.reserve.call_count,1)

    def test_hybrid_budget_and_direction(self):
        from semantic import HybridEvaluator
        model=HybridEvaluator(self.budget,[],post=self.post)
        self.assertIsNone(model.consider(Request(tuple(reversed(self.request.facts)),())).candidate)
        self.post.assert_not_called()
        self.post.side_effect=[
            response(dict(note="No draft.",evidence=["a","b"],contradiction=False,
                          uncertainty="",candidate="")),
            response(dict(PROPOSAL,strategy="Use a checklist."))]
        req=Request((Fact("a","Teams use checklists to prevent omissions."),self.request.facts[1]),())
        self.assertEqual(model.consider(req).candidate,PROPOSAL["question"])
        self.assertEqual(self.budget.reserve.call_count,2)

    def test_hybrid_contradiction(self):
        from semantic import HybridEvaluator
        model=HybridEvaluator(self.budget,[],post=self.post)
        req=Request((Fact("a","Teams use checklists to prevent omissions."),self.request.facts[1]),())
        self.post.side_effect=[response(dict(note="Conflict.",evidence=["a","b"],
                               contradiction=True,uncertainty="",candidate=""))]
        self.assertTrue(model.consider(req).contradiction)
        self.assertEqual(self.post.call_count,1)

    def test_prior_never_exempt(self):
        from semantic import EvidenceEvaluator
        q="Would checklists reduce the items movers forget?"
        m=EvidenceEvaluator(self.budget,[q],sources=[SOURCE,TARGET],post=self.post)
        original=m.corpus
        self.assertFalse(m.transfer_novel(q,SOURCE,TARGET))
        self.assertEqual(m.corpus,original)
        self.assertEqual(m.match,"exact")

    def test_other_sources_preserved(self):
        from semantic import EvidenceEvaluator
        m=EvidenceEvaluator(self.budget,[],sources=[SOURCE,TARGET,"Other memory."],post=self.post)
        def check(q):
            self.assertEqual(m.corpus,("Other memory.",))
            raise TimeoutError
        with patch.object(m,"novel",side_effect=check):
            with self.assertRaises(TimeoutError):
                m.transfer_novel("Would checklists reduce the items movers forget?",SOURCE,TARGET)
        self.assertEqual(len(m.corpus),3)
