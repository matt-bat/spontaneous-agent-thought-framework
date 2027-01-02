import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock
from causal_training import seed
from mechanism_store import revoke
from semantic_memory import SemanticMemory,RoleMemory,MatchedMemory,embed,pick
from worker import State,Limits,Budget,Halt


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state=State(Path(tmp.name)/"db")
        self.web=seed(self.state)
        limits=Limits()
        budget=Budget(self.state,self.state.claim(limits,False),limits,Event())
        self.post=Mock()
        self.model=RoleMemory(budget,[],post=self.post)
        self.model.bind_store(self.state,self.web,lambda p:True)

    def test_ambiguous_or_unrelated(self):
        items=[Mock(triggers=("alert",)),Mock(triggers=("review",))]
        for vec in ([[1,0],[1,0],[1,0],[1,0]],[[1,0],[1,0],[0,1],[0,1]]):
            self.assertIsNone(pick("source","target",items,vec)[0])
        self.assertIs(pick("source","target",items,[[1,0],[1,0],[1,0],[0,1]])[0],items[0])

    def test_semantic_match_without_trigger(self):
        def post(route,body,timeout):
            rows=body["input"]
            return dict(prompt_eval_count=20,embeddings=[[1,0],[1,0]]+
                        [[1,0] if "identity cues" in x else [0,1] for x in rows[2:]])
        self.post.side_effect=post
        rule=self.model.select_rule("Mask personal details","Favoritism in hiring")
        self.assertEqual(rule.run,"review-0-0")

    def test_visibility(self):
        self.model.bind_store(self.state,self.web,lambda p:False)
        self.assertIsNone(self.model.select_rule("hide","bias"))
        self.post.assert_not_called()

    def test_revoked_while_embedding(self):
        def post(route,body,timeout):
            revoke(self.state,"review-0-0")
            return dict(prompt_eval_count=5,embeddings=[[1,0]]*len(body["input"]))
        self.post.side_effect=post
        with self.assertRaises(Halt):
            self.model.select_rule("hide","bias")

    def test_bad_vectors(self):
        self.post.return_value=dict(prompt_eval_count=10,embeddings=[[1,0],[1]])
        with self.assertRaises(ValueError):
            embed(self.model,["a","b"])

    def test_low_budget(self):
        self.model.budget.tokens=14000
        self.assertEqual(self.model.select_rule("hide","bias").run,"review-0-0")
        self.post.assert_not_called()

    def test_hard_rejection_not_rescued(self):
        p=dict(question="Would workers check their own counts to reduce errors?",
               action="Check own counts",metric="Inventory errors")
        for model in (self.model,MatchedMemory(self.model.budget,[],post=self.post)):
            self.assertTrue(model.screen("Use independent review to catch mistakes.",
                                         "Workers miss errors in inventory counts.",p,""))
        self.post.assert_not_called()


    def test_target_clause_recovery_and_direction(self):
        from causal import causal_check
        a="Factories use insulation to slow cooling."
        b="Meals arrive cold because containers lose heat."
        p=dict(action="Containers",metric="Temperature of meals",
               question="Would insulating meal containers reduce heat loss from meals?")
        self.assertEqual(causal_check(a,b,p),"unlinked_action")
        self.model.budget.tokens=16000
        self.assertIsNone(self.model.screen(a,b,p,""))
        self.assertIn("insulating",p["action"])
        p["question"]="Would not insulating meal containers reduce heat loss from meals?"
        self.assertEqual(self.model.screen(a,b,p,""),"direction_conflict")

    def test_no_need(self):
        p=dict(action="Send reminders",metric="Attendance",
               question="Would concert reminders increase attendance?")
        self.assertEqual(self.model.screen("Send reminders to reduce absences.",
                         "The archivist catalogs concert programs.",p,""),"no_target_need")

    def test_uncertain_semantics(self):
        p=dict(action="Improved garment design",metric="Walking distance",
               question="Would changing garment designs reduce workers' walking distance?")
        self.post.return_value=dict(embeddings=[[1,0],[0,1],[0,1],[0,1],[0,1]],prompt_eval_count=21)
        self.assertTrue(self.model.screen("Place tools nearby to shorten walks.",
                        "Workers walk long distances between machines.",p,""))
        self.post.assert_called_once()
