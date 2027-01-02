import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock
from adaptive_memory import CachedMemory, WeightedMemory, weights
from causal_training import seed
from mechanism_store import records, revoke
from semantic_memory import pick
from worker import State, Budget, Limits, Halt


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state=State(Path(folder.name)/"agent.db")
        self.web=seed(self.state)
        self.allow=lambda path:True
        self.sizes=[]
        self.start()

    def start(self,cls=CachedMemory):
        limits=Limits(tokens=100000,daily=200000,calls=16)
        budget=Budget(self.state,self.state.claim(limits,False),limits,Event())
        def post(route,data,timeout):
            texts=data["input"]
            self.sizes.append(len(texts))
            return dict(prompt_eval_count=12,embeddings=[
                [1,0] if i<2 or "identity cues" in t else [0,1] for i,t in enumerate(texts)])
        self.model=cls(budget,[],post=post)
        self.model.resolve_revision=lambda timeout:"v1"
        self.model.bind_store(self.state,self.web,self.allow)

    def select(self):
        return self.model.select_rule("Remove names","Favoritism in scoring")

    def test_disk_restart_and_moving_tag(self):
        first=self.select()
        self.state.pause()
        self.state=State(self.state.path)
        self.state.pause(False)
        self.start(WeightedMemory)
        self.assertEqual(self.select(),first)
        self.model.resolve_revision=lambda timeout:"v2"
        self.assertEqual(self.select(),first)
        self.assertEqual(self.sizes,[10,2,10])

    def test_unknown_revision_is_uncached(self):
        self.model.resolve_revision=lambda timeout:None
        self.select()
        self.select()
        self.assertEqual(self.sizes,[10,10])
        with self.state.write() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM mechanism_vectors").fetchone()[0],0)

    def test_version_changed_during_inference(self):
        self.model.resolve_revision=Mock(side_effect=["v1","v2"])
        with self.assertRaises(Halt):
            self.select()
        with self.state.write() as db:
            self.assertIsNone(db.execute("SELECT * FROM mechanism_vectors").fetchone())

    def test_revoke_and_scope(self):
        first=self.select()
        self.model.bind_store(self.state,self.web,lambda path:False)
        self.assertIsNone(self.select())
        self.assertEqual(self.sizes,[10])
        revoke(self.state,first.run)
        with self.state.write() as db:
            self.assertIsNone(db.execute("SELECT * FROM mechanism_vectors WHERE run=?",(first.run,)).fetchone())

    def test_cache_repairs(self):
        first=self.select()
        for raw in ("bad","[0,0]","[1]"):
            with self.state.write() as db:
                db.execute("UPDATE mechanism_vectors SET vector=? WHERE run=?",(raw,first.run))
            if raw=="[1]":
                with self.assertRaises(Halt):
                    self.select()
            self.assertEqual(self.select(),first)
            self.assertEqual(self.sizes[-1],3)

    def test_confidence_reversible_scoped_and_decayed(self):
        first=self.select()
        with self.state.write() as db:
            child=next(r for r in records(db).values() if r.run!=first.run)
            db.execute("INSERT INTO inbox SELECT 'child',scope,created,proposal FROM inbox WHERE run=?",(child.run,))
            db.execute("INSERT INTO feedback VALUES('child',?,NULL)",(child.digest,))
            db.execute("INSERT INTO mechanism_use VALUES('child',?)",(first.run,))
        def score(guard=self.allow,days=0):
            with self.state.write() as db:
                return weights(db,[first],self.web,guard,self.state.clock()+86400*days)[first.run]
        self.assertEqual(score(),.5)
        self.state.rate("child","useful",self.web,self.allow)
        self.assertAlmostEqual(score(),.6,places=5)
        self.assertAlmostEqual(score(days=30),2.5/4.5,places=5)
        self.assertEqual(score(lambda path:path!=child.evidence),.5)
        for rating in ("dismissed","duplicate",None):
            self.state.rate("child",rating,self.web,self.allow)
            self.assertAlmostEqual(score(),.4 if rating else .5,places=5)

    def test_warm_in_chunks_without_partial_selection(self):
        from dataclasses import replace
        budget=self.model.budget
        budget.limits=replace(budget.limits,tokens=4096)
        self.assertIsNone(self.select())
        self.assertEqual(self.model.scores["warmed"],4)
        self.assertTrue(self.model.scores["fallback"])
        budget.limits=replace(budget.limits,tokens=8192)
        self.select()
        self.assertEqual(self.model.scores["hits"],4)
        self.assertEqual(self.sizes,[4,6])

    def test_revoke_during_embedding(self):
        original=self.model.post
        def changed(*args):
            revoke(self.state,"review-0-0")
            return original(*args)
        self.model.post=changed
        with self.assertRaises(Halt):
            self.select()
        with self.state.write() as db:
            self.assertIsNone(db.execute("SELECT * FROM mechanism_vectors").fetchone())

    def test_weighted_tie_and_floor(self):
        options=[Mock(run=k,triggers=()) for k in "ab"]
        def choose(v):
            return pick("s","t",options,[[1,0],[1,0],v,v],confidence={"a":.95,"b":.1})[0]
        self.assertIs(choose([1,0]),options[0])
        self.assertIsNone(choose([.3,.953939]))
