import http.client
import secrets
import tempfile
import threading
import unittest
from pathlib import Path

from cognition import Decision
from host_runtime import Runtime
from live_demo import fixture
from thought_service import Server
from thought_sdk import Client, ServiceError


class Alternate:
    def __init__(self, budget, past, **options):
        self.budget = budget

    def consider(self, request):
        self.budget.reserve(1)
        return Decision("Shared capacity.", tuple(f.id for f in request.facts),
                        "Can kiln staggering reduce server spikes?", "Needs testing.")


class HostTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runtime = Runtime(Path(tmp.name)/"test.db", fixture(), factory=Alternate)
        self.token = secrets.token_urlsafe(32)
        self.server = Server(self.runtime, self.token, 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.runtime.close)
        thread = threading.Thread(target=self.server.serve_forever,args=(.025,), daemon=True)
        thread.start()
        self.addCleanup(self.server.shutdown)
        self.client = Client(self.token, self.server.server_port)

    def test_end_to_end(self):
        self.runtime.start()
        self.assertEqual(self.client.capabilities()["version"], "1.0")
        run = self.client.start("cooldown", "same")
        receipt = self.client.wait(run["id"], 3)
        self.assertEqual(receipt["status"], "accepted")
        self.assertEqual(receipt["reserved"], 1)
        self.assertEqual(self.client.start("cooldown", "same"), run)
        self.client.feedback(receipt["proposal"], "useful")
        self.assertEqual(self.client.thoughts()[0]["rating"], "useful")
        self.assertEqual(self.client.cancel(run["id"])["status"], "accepted")

    def test_approval_and_revocation(self):
        from causal import LearningEvaluator
        self.runtime.start()
        receipt=self.client.wait(self.client.start("cooldown","lesson")["id"],3)
        key=receipt["proposal"]
        with self.assertRaises(ServiceError):
            self.client.mechanisms()
        self.runtime.factory=LearningEvaluator
        self.assertIn("mechanisms",self.client.capabilities()["features"])
        args=(key,["cooldown"],"Space retries to avoid overload.")
        with self.assertRaises(ServiceError):
            self.client.approve_mechanism(*args)
        self.client.feedback(key,"useful")
        self.assertEqual(self.client.mechanisms(),[])
        self.client.approve_mechanism(*args)
        self.assertEqual(self.client.mechanisms()[0]["id"],key)
        self.client.revoke_mechanism(key)
        self.assertEqual(self.client.mechanisms(),[])

    def test_cancel_running(self):
        entered, released = threading.Event(), threading.Event()
        class Slow(Alternate):
            def consider(self, request):
                entered.set()
                released.wait(3)
                return super().consider(request)
        self.runtime.factory = Slow
        self.runtime.start()
        rid = self.client.start()["id"]
        self.assertTrue(entered.wait(2))
        self.assertEqual(self.client.cancel(rid)["status"], "cancelled")
        released.set()
        self.runtime.close()
        self.assertEqual(self.client.thoughts(), [])

    def test_cancel_queued(self):
        rid = self.client.start()["id"]
        self.assertEqual(self.client.cancel(rid)["status"], "cancelled")
        self.assertFalse(self.runtime.step())

    def test_denied(self):
        with self.assertRaises(ServiceError) as exc:
            Client("wrong", self.server.server_port).thoughts()
        self.assertEqual(exc.exception.status,401)
        for headers in [{"Origin":"https://example.org"},{"Host":"example.org"}]:
            conn = http.client.HTTPConnection("127.0.0.1",self.server.server_port)
            conn.request("GET","/v1/thoughts", headers={**headers,"Authorization":"Bearer "+self.token})
            self.assertEqual(conn.getresponse().status, 403)
            conn.close()

    def test_bad_requests(self):
        for body in [{"focus":None,"key":"ok","extra":True},{"focus":42,"key":"key"}]:
            with self.assertRaises(ServiceError):
                self.client.request("runs",body)
        with self.assertRaises(ServiceError) as exc:
            self.client.observe("a","a"*66000,"cooldown","anon")
        self.assertEqual(exc.exception.status,413)

    def test_limits(self):
        self.client.paused(True)
        with self.assertRaises(ServiceError):
            self.client.start()
        self.client.paused(False)
        for i in range(8):
            self.client.start(key=str(i))
        with self.assertRaises(ServiceError) as exc:
            self.client.start()
        self.assertEqual(exc.exception.status,429)

    def test_ingest_and_forget(self):
        args = ("test","Stagger jobs","cooldown","fixture")
        oid = self.client.observe(*args)["id"]
        self.assertEqual(self.client.observe(*args)["id"], oid)
        with self.assertRaises(ServiceError):
            self.client.observe("test","Different","cooldown","fixture")
        self.runtime.start()
        run = self.client.start(oid)
        self.assertEqual(self.client.wait(run["id"], 3)["status"], "accepted")
        self.assertEqual(len(self.client.thoughts()), 1)
        self.assertTrue(self.client.forget(oid)["deleted"])
        self.assertEqual(self.client.thoughts(), [])
        with self.assertRaises(ServiceError):
            self.client.start(oid)

    def test_single_instance(self):
        self.runtime.start()
        other = Runtime(self.runtime.state.path,fixture(),factory=Alternate)
        with self.assertRaisesRegex(RuntimeError,"already served"):
            other.start()
        self.runtime.close()
        other.start()
        other.close()

    def test_recovery_never_replays(self):
        rid = self.client.start(key="before")["id"]
        self.runtime.start()
        self.assertEqual(self.client.status(rid)["status"],"interrupted")
        self.assertEqual(self.client.start(key="before")["id"],rid)
        self.assertFalse(self.client.thoughts())

    def test_stale(self):
        rid = self.client.start(key="stale")["id"]
        with self.runtime.state.write() as db:
            db.execute("UPDATE jobs SET created=0")
        self.assertFalse(self.runtime.step())
        self.assertEqual(self.client.status(rid)["status"],"expired")

    def test_api_contract(self):
        import json
        from thought_service import dispatch
        spec = json.loads((Path(__file__).parent/"docs"/"openapi.json").read_text())
        for path in ("capabilities","thoughts"):
            schema = spec["paths"]["/"+path]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
            self.assertEqual(set(schema["properties"]),set(dispatch(self.runtime,"GET","/v1/"+path,{})))

    def test_sdk_invalid_id(self):
        for action in [self.client.cancel,self.client.status]:
            with self.assertRaises(ValueError):
                action("../shutdown")

    def test_gateway_boundary(self):
        from thought_gateway import child_env, activity
        from unittest.mock import patch
        import os
        with patch.dict(os.environ,THOUGHT_TOKEN=self.token,SECRET_TEST="test"):
            self.assertFalse({"SECRET_TEST","THOUGHT_TOKEN"} & set(child_env()))
        self.assertTrue(activity(b'{"jsonrpc":"2.0","method":"tools/call","id":0}'))
        self.assertFalse(activity(b'{"jsonrpc":"2.0","method":"tools/list","id":1}'))
        self.assertFalse(activity(b'invalid'))

    def test_atlas_requires_explicit_enable(self):
        with self.assertRaises(ServiceError) as error:
            self.client.atlas()
        self.assertEqual(error.exception.status,403)
        self.runtime.allow_atlas = True
        self.client.observe("event","PRIVATE","retries","synthetic")
        atlas = self.client.atlas()
        self.assertEqual(len(atlas["nodes"]),3)
        self.assertNotIn("PRIVATE",str(atlas))
        self.runtime.guard = lambda ids: "retries" not in ids
        scoped = self.client.atlas()
        self.assertEqual([n["id"] for n in scoped["nodes"]],["cooldown"])
        self.assertEqual(scoped["edges"],[])

    def test_atlas_filters_prohibited_pairs(self):
        self.runtime.allow_atlas = True
        self.runtime.guard = lambda ids: ids != ("retries","cooldown")
        atlas = self.client.atlas()
        self.assertFalse(atlas["edges"])
        self.assertTrue(all(not n["weights"] for n in atlas["nodes"]))
