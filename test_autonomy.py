import json
from dataclasses import replace
import tempfile
from pathlib import Path
from random import Random
from unittest import TestCase
from unittest.mock import Mock,patch
from autonomy import AutonomousExplorer,application_key
from exploration import GuardedExplorer
from thought_layer import Web,Link,Node
from worker import State,run_once,Limits,fingerprint

SOURCE="Teachers send reminders to reduce missed lessons."
TARGET="Players forget scheduled matches"
ASK="Would sending reminders reduce matches forgotten by players?"


class AutonomousTests(TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/"state"
        self.now=1800000000
        self.state=State(self.path,clock=lambda:self.now)
        self.nodes=[Node(k,k,None,(0,0,0),text=t) for k,t in zip("abc",(SOURCE,TARGET,"Isolated"))]
        self.web=Web(self.nodes,[Link("a","b","e")])
        self.model=AutonomousExplorer(Mock(),[])
        self.allow=lambda p:True
        self.model.bind_store(self.state,self.web,self.allow)

    def test_permission_and_orphans(self):
        for i in range(30):
            self.assertEqual(self.model.origins(self.web,self.allow,Random(i)),("a",))
        for guard in (lambda p:len(p)==1,lambda p:"b" not in p):
            self.assertEqual(self.model.origins(self.web,guard,Random(3)),())
        empty=Web(self.nodes,[])
        self.assertEqual(self.model.origins(empty,self.allow,Random(1)),())

    def test_unseen_and_changed_origin(self):
        nodes=self.nodes+[replace(self.nodes[0],id="d")]
        web=Web(nodes,[Link("a","b","e"),Link("d","b","f")])
        self.model.history[fingerprint(web,("a","b"))]=(3,self.now)
        self.assertEqual(self.model.origins(web,self.allow,Random(1)),("d",))

    def test_manual_focus_still_wins(self):
        class Probe(AutonomousExplorer):
            def origins(self,*args):
                raise AssertionError("focus ignored")
            def ask(self,*args,**kwargs):
                return dict(action="",metric="",question="")
        result=run_once(self.web,self.allow,self.state,evaluator_factory=Probe,
                        focus="b",seed=7,limits=Limits(cycles=1))
        self.assertEqual(result["status"],"abstained")

    def test_concept_and_target_separation(self):
        def key(s,t,q):
            return application_key(s,t,q)
        self.assertEqual(key(SOURCE,TARGET,ASK),key("Coaches send alerts",TARGET,
                         "Could an alert help players remember matches?"))
        self.assertNotEqual(key(SOURCE,TARGET,ASK),key(SOURCE,"Teachers forget meetings",ASK))
        self.assertNotEqual(key(SOURCE,TARGET,ASK),key("Use checklists",TARGET,"Would a checklist help?"))

    def test_old_evidence_restart_and_revocation(self):
        ids=("a","b")
        raw=json.dumps(dict(evidence=ids,candidate=ASK))
        with self.state.write() as db:
            db.execute("INSERT INTO inbox VALUES('r','test',?,?)",(self.now,raw))
            db.execute("INSERT INTO feedback VALUES('r',?,NULL)",(fingerprint(self.web,ids),))
        self.now+=86400*90
        state=State(self.path,clock=lambda:self.now)
        self.assertEqual(state.recent(self.web,self.allow),[])
        with patch.object(GuardedExplorer,"screen",return_value=None):
            def screen(web,guard):
                self.model.bind_store(state,web,guard)
                return self.model.screen("Teams send notifications",TARGET,
                                         dict(question="Would notifications help players recall matches?"),"")
            self.assertEqual(screen(self.web,self.allow),"prior_application")
            self.assertIsNone(screen(self.web,lambda p:p!=ids))
            changed=Web([replace(n,text="Different") if n.id=="a" else n for n in self.nodes],[])
            self.assertIsNone(screen(changed,self.allow))
            with state.write() as db:
                db.execute("DELETE FROM inbox WHERE run='r'")
            self.assertIsNone(screen(self.web,self.allow))
