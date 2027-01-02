import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from causal import causal_check, LearningEvaluator
from causal_training import seed
from cognition import Fact, Request
from mechanism_store import approve,records,retrieve,revoke
from worker import State,Halt


class CausalTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"state.db"
        self.state=State(self.path)
        self.web=seed(self.state)
        self.allow=lambda path: True
        self.run="review-0-7"
        self.source="Editors require independent verification to prevent errors."
        self.target="Writers overlook errors in manuscript drafts."
        self.p={"question":"Would independent verification reduce manuscript errors for writers?",
                "action":"independent verification","metric":"manuscript errors"}

    def test_direction(self):
        self.assertIsNone(causal_check(self.source,self.target,self.p))
        bad=dict(self.p,question="Would reviewing your own manuscript reduce errors?")
        self.assertEqual(causal_check(self.source,self.target,bad),"direction_conflict")
        self.assertEqual(causal_check(self.source,"Writers already use verification.",self.p),"existing_practice")

    def test_reload_permissions_and_edit(self):
        state=State(self.path,clock=lambda:self.state.clock()+900000)
        r=retrieve(state,self.web,self.allow,self.source)
        self.assertEqual(r.run,self.run)
        self.assertIsNone(retrieve(state,self.web,lambda p:p!=r.evidence,self.source))
        from dataclasses import replace
        k=r.evidence[0]
        self.web.nodes[k]=replace(self.web.nodes[k],text="Changed")
        self.assertIsNone(retrieve(state,self.web,self.allow,self.source))

    def test_dismiss(self):
        self.state.rate(self.run,"dismissed",self.web,self.allow)
        self.assertIsNone(retrieve(self.state,self.web,self.allow,self.source))
        with self.assertRaises(LookupError):
            approve(self.state,self.web,self.allow,self.run,["verification"],"Require independent review.")

    def test_revoke_during_call(self):
        def post(*args):
            revoke(self.state,self.run)
            return dict(prompt_eval_count=5,eval_count=10,done=True,done_reason="stop",
                        response=json.dumps(self.p))
        model=LearningEvaluator(Mock(reported=0),[],post=post)
        model.bind_store(self.state,self.web,self.allow)
        with self.assertRaises(Halt):
            model.consider(Request((Fact("a",self.source),Fact("b",self.target)),()))

    def test_child_invalidated(self):
        with self.state.write() as db:
            db.execute("INSERT INTO inbox SELECT 'child',scope,created,proposal FROM inbox WHERE run=?",(self.run,))
            db.execute("INSERT INTO feedback SELECT 'child',fingerprint,'useful' FROM feedback WHERE run=?",(self.run,))
            db.execute("INSERT INTO mechanism_use VALUES('child',?)",(self.run,))
        with self.assertRaises(ValueError):
            approve(self.state,self.web,self.allow,"child",["test"],"Independent verification.")
        self.assertTrue(revoke(self.state,self.run))
        self.assertFalse(revoke(self.state,self.run))
        with self.state.write() as db:
            self.assertEqual(len(records(db)),7)
            self.assertIsNone(db.execute("SELECT run FROM inbox WHERE run='child'").fetchone())


    def test_copying_equipment(self):
        p=dict(action="reusing shipping boxes",metric="packaging waste",
               question="Would reusing shipping boxes reduce packaging waste for theater crews?")
        self.assertEqual(causal_check("Retailers reuse shipping boxes to reduce packaging waste.",
                                     "Theater crews discard usable scenery.",p),"copied_source_object")

    def test_worker_learns_and_forgets(self):
        from worker import run_once,Limits
        from thought_layer import Node,Link,Web
        web=Web([*self.web.nodes.values(),Node("a","a",None,(0,0,0),text=self.source),
                 Node("b","b",None,(0,0,0),text=self.target)],[Link("a","b","ab")])
        seen=[]
        def post(route,body,timeout):
            if route=="generate":
                seen.append(body["prompt"])
                return dict(prompt_eval_count=20,eval_count=10,done=True,done_reason="stop",
                            response=json.dumps(self.p))
            return dict(prompt_eval_count=10,embeddings=[[1,0]]+[[0,1]]*(len(body["input"])-1))
        result=run_once(web,self.allow,self.state,focus="a",evaluator_factory=LearningEvaluator,
                        post=post,limits=Limits(cycles=1,tokens=32768))
        self.assertEqual(result["status"],"accepted")
        self.assertIn("reviewed_principle",seen[0])
        with self.state.write() as db:
            self.assertEqual(db.execute("SELECT parent FROM mechanism_use WHERE child=?",
                             (result["id"],)).fetchone()[0],self.run)
        revoke(self.state,self.run)
        self.assertNotIn(result["id"],[r["id"] for r in self.state.recent(web,self.allow)])
