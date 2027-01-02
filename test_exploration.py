import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

from adaptive_memory import weights
from causal_training import seed
from exploration import ContextExplorer, Explorer, affinity, transfer_error
from mechanism_store import records
from thought_layer import Web,Node,Link
from worker import State,run_once,Limits,fingerprint


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state=State(Path(tmp.name)/"db")
        self.web=Web([Node(k,k,None,(0,0,0),text=k+" observation") for k in "abc"],
                     [Link("a","b","ab"),Link("a","c","ac")])
        self.allow=lambda p:True

    def test_depleted_routes_recover(self):
        model=Explorer(Mock(),[])
        model.bind_store(self.state,self.web,self.allow)
        routes={(("a",),k):1 for k in "bc"}
        key=fingerprint(self.web,("a","b"))
        model.history[key]=(3,model.now)
        self.assertEqual(list(model.prioritize(routes)),[(("a",),"c")])
        model.history[fingerprint(self.web,("a","c"))]=(1,model.now)
        before=model.prioritize(routes)[(("a",),"b")]
        model.now+=86400*30
        self.assertGreater(model.prioritize(routes)[(("a",),"b")],before)
        model.ratings[key]="duplicate"
        self.assertLess(model.prioritize(routes)[(("a",),"b")],before*2)

    def test_real_worker_abstentions_restart_and_rollback(self):
        seen=[]
        class Probe(ContextExplorer):
            def ask(self,*args,**kwargs):
                return dict(question="",action="",metric="")
            def consider(self,req):
                seen.append(req.facts[-1].id)
                return super().consider(req)
        def attempt(commit=None):
            return run_once(self.web,self.allow,State(self.state.path),focus="a",seed=15,
                            evaluator_factory=Probe,limits=Limits(cycles=1),commit=commit)
        with self.assertRaises(RuntimeError):
            attempt(Mock(side_effect=RuntimeError("rollback")))
        for _ in range(2):
            self.assertEqual(attempt()["status"],"abstained")
        self.assertEqual(seen[0],seen[1])
        self.assertNotEqual(seen[1],seen[2])
        with self.state.write() as db:
            self.assertEqual(db.execute("SELECT sum(attempts) FROM route_visits").fetchone()[0],2)

    def test_access_and_changed_graph(self):
        model=Explorer(Mock(),[])
        model.bind_store(self.state,self.web,lambda p:len(p)<2)
        model.pending=[("a","b")]
        with self.state.write() as db:
            model.save_visits(db)
            self.assertIsNone(db.execute("SELECT * FROM route_visits").fetchone())
        changed=Web([replace(n,text="changed") for n in self.web.nodes.values()],[])
        self.assertNotEqual(fingerprint(self.web,("a","b")),fingerprint(changed,("a","b")))

    def test_context_specific_learning(self):
        web=seed(self.state)
        with self.state.write() as db:
            parent=list(records(db).values())[0]
            pair=("a","b")
            web=Web([*web.nodes.values(),self.web.nodes["a"],
                     replace(self.web.nodes["b"],text="Booking queues are crowded")],[])
            db.execute("INSERT INTO inbox VALUES('x','sample',?,?)",
                       (self.state.clock(),json.dumps(dict(evidence=pair))))
            db.execute("INSERT INTO mechanism_use VALUES('x',?)",(parent.run,))
            db.execute("INSERT INTO feedback VALUES('x',?,'useful')",(fingerprint(web,pair),))
            def score(t):
                return weights(db,[parent],web,self.allow,self.state.clock(),affinity(t))[parent.run]
            self.assertGreater(score("Long lines and crowded desks"),.5)
            self.assertEqual(score("Operators forget deadlines"),.5)
            db.execute("UPDATE feedback SET rating='dismissed' WHERE run='x'")
            self.assertLess(score("Long lines and crowded desks"),.5)
            self.assertEqual(score("Operators forget deadlines"),.5)

    def test_previous_actor_and_outcome_failures(self):
        examples=[
            ("Roasters sell monthly subscriptions to stabilize income.","Illustrators face inconsistent revenue",
             "Would roasters implement a monthly subscription service to stabilize the income of illustrators?"),
            ("Adjustable music stands reduce neck discomfort for performers.","Sculptors report back discomfort at benches",
             "Would using adjustable music stands for performers reduce neck discomfort compared to benches?"),
            ("Inspectors check recurring payments for errors.","Patrons struggle with incorrect charges",
             "Would automatic payment reminders reduce incorrect charges for patrons?"),
            ("Teachers remind pupils to verify answers.","Trainees forget to submit practice sheets",
             "Would peer reviews of trainee practice sheets reduce the number of corrections?")]
        for example in examples:
            with self.subTest(example=example):
                self.assertIsNotNone(transfer_error(*example))
        self.assertIsNone(transfer_error("Adjustable stands reduce discomfort.",
            "Baristas report discomfort at fixed counters",
            "Would adjusting the height of the barista counter reduce their reported discomfort?"))


    def test_role_and_flow_direction(self):
        from exploration import direction_error
        source="Builders reuse leftover boards to reduce waste."
        self.assertTrue(direction_error(source,"Would artists discard paper by recycling it?"))
        self.assertTrue(direction_error(source,"Would advising builders to throw away scraps reduce waste?"))
        self.assertIsNone(direction_error(source,"Would recycling scraps reduce the amount discarded?"))
        self.assertIsNone(direction_error(source,"Would reusing scraps instead of discarding them reduce costs?"))
        source="Panels hide candidate names before scoring."
        self.assertTrue(direction_error(source,"Would masking the judges reduce favoritism?"))
        self.assertIsNone(direction_error(source,"Would hiding names from judges reduce favoritism?"))
