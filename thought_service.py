"""Authenticated loopback service. Start explicitly from a supervisor or terminal."""
import argparse
import hmac
import json
import os
import re
import secrets
import threading
import subprocess
import sys
import time
from thought_sdk import Client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from host_runtime import Fault, Runtime
from memory import Memory, unique_fields


INSTANCE = os.environ.get("THOUGHT_INSTANCE") or secrets.token_hex(16)


def dispatch(runtime, method, path, body):
    def fields(*names):
        if type(body) is not dict or set(body) != set(names):
            raise Fault(400, "invalid_fields")

    learning=getattr(runtime.factory,"learning_enabled",False) is True
    if learning and method=="GET" and path=="/v1/mechanisms":
        from mechanism_store import records
        with runtime.lock:
            web=runtime.view()
            with runtime.state.write() as db:
                items=records(db).values()
            return {"items":[{"id":r.run,"triggers":list(r.triggers),"principle":r.principle,
                              "reviewed":r.reviewed,"evidence":list(r.evidence)}
                             for r in items if r.visible(web,runtime.guard)]}
    if learning and method=="POST" and re.fullmatch(r"/v1/mechanisms/[a-f0-9]{32}/(approve|revoke)",path):
        from mechanism_store import approve,revoke
        run=path.split("/")[-2]
        with runtime.lock:
            if path.endswith("/approve"):
                fields("triggers","principle")
                approve(runtime.state,runtime.view(),runtime.guard,run,**body)
            else:
                fields()
                if not revoke(runtime.state,run):
                    raise Fault(404,"unknown_mechanism")
            return {"ok":True}
    if method == "GET":
        if path == "/v1/capabilities":
            return {"version": "1.0", "pid": os.getpid(), "instance": INSTANCE, "idle": runtime.idle, "daily_reserved": runtime.state.usage(),
                    "wave": runtime.wave_mode, "features": ["runs","cancel","thoughts","feedback","activity","pause"] + ([] if runtime.wave_mode=="cross" else ["observations"]) + (["atlas"] if runtime.allow_atlas else []) + (["mechanisms"] if learning else [])}
        if path == "/v1/atlas":
            return runtime.atlas()
        if path == "/v1/thoughts":
            return {"items": runtime.state.recent(runtime.view(), runtime.guard)}
        if re.fullmatch(r"/v1/runs/[a-f0-9]{32}", path):
            return runtime.status(path.split("/")[-1])
    elif method == "POST":
        if path == "/v1/runs":
            fields("key","focus")
            return runtime.submit(**body)
        if path == "/v1/activity":
            fields()
            return runtime.activity()
        if path == "/v1/pause":
            fields("paused")
            if type(body["paused"]) is not bool:
                raise Fault(400, "expected_boolean")
            runtime.state.pause(body["paused"])
            return body
        if path == "/v1/observations":
            fields("key","text","source","related")
            return runtime.observe(**body)
        if path == "/v1/forget":
            fields("id")
            return runtime.forget(body["id"])
        if re.fullmatch(r"/v1/runs/[a-f0-9]{32}/cancel", path):
            fields()
            return runtime.status(path.split("/")[-2], cancel=True)
        if re.fullmatch(r"/v1/thoughts/[a-f0-9]{32}/feedback", path):
            fields("rating")
            runtime.state.rate(path.split("/")[-2], body["rating"], runtime.view(), runtime.guard)
            return {"ok": True}
    raise Fault(404, "unknown_route")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle_request(self):
        self.close_connection = True
        try:
            if self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"] or "Origin" in self.headers:
                raise Fault(403, "local_clients_only")
            auth = self.headers.get_all("Authorization", [])
            if len(auth) != 1 or not hmac.compare_digest(auth[0].encode(), self.server.auth):
                raise Fault(401, "unauthorized")
            lengths = self.headers.get_all("Content-Length", ["0"])
            if (len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit()
                    or "Transfer-Encoding" in self.headers):
                raise Fault(400, "invalid_length")
            size = int(lengths[0])
            if size > 65536:
                raise Fault(413, "body_limit")
            body = {}
            if self.command == "POST":
                if self.headers.get_content_type() != "application/json":
                    raise Fault(415, "json_required")
                body = json.loads(self.rfile.read(size).decode(), object_pairs_hook=unique_fields)
            if self.path == "/v1/shutdown" and self.command == "POST" and body == {}:
                result = {"stopping": True}
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            else:
                result = dispatch(self.server.runtime, self.command, self.path, body)
            status = 200
        except Fault as error:
            result, status = {"error":error.code}, error.status
        except (ValueError, TypeError, RecursionError):
            result, status = {"error":"invalid_request"}, 400
        except LookupError:
            result, status = {"error":"unavailable"}, 404
        except Exception:
            result, status = {"error":"service_failure"}, 503
        data = json.dumps(result, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = handle_request


class Server(ThreadingHTTPServer):
    allow_reuse_address = False
    def __init__(self, runtime, token, port=8176):
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token):
            raise ValueError("THOUGHT_TOKEN must be a random URL-safe token of 32-128 characters")
        self.auth = ("Bearer " + token).encode()
        self.runtime = runtime
        super().__init__(("127.0.0.1", port), Handler)

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(5)
        return sock, addr


def main():
    if sys.argv[1:] == ["--stop"]:
        client = Client(timeout=1)
        instance = client.capabilities()["instance"]
        client.request("shutdown", {})
        deadline = time.monotonic()+12
        while time.monotonic() < deadline:
            time.sleep(.05)
            try:
                if client.capabilities()["instance"] != instance:
                    break
            except TimeoutError:
                continue
            except (ConnectionRefusedError, ConnectionResetError, ConnectionAbortedError):
                break
        else:
            raise TimeoutError("service did not finish shutdown")
        print("Service stopped")
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--background", action="store_true")
    parser.add_argument("--database", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--snapshot")
    source.add_argument("--demo", action="store_true")
    evaluation = parser.add_mutually_exclusive_group()
    evaluation.add_argument('--causal',action='store_true',help='check intervention and effect direction')
    evaluation.add_argument('--autonomous-learn',action='store_true',help='choose eligible origins and suppress repeated applications across sessions')
    evaluation.add_argument('--explore-learn',action='store_true',help='adaptive exploration, causal checks and context-specific feedback')
    evaluation.add_argument('--cached-learn',action='store_true',help='cache approved mechanism embeddings in SQLite')
    evaluation.add_argument('--adaptive-learn',action='store_true',help='cache approved embeddings and weight matches by reviewed outcomes')
    evaluation.add_argument('--semantic-learn',action='store_true',help='rank approved mechanisms and review weak evidence matches')
    evaluation.add_argument('--learn',action='store_true',help='causal checks and reviewer-approved memory')
    evaluation.add_argument('--discover',action='store_true',help='experimental open-vocabulary mechanism discovery')
    evaluation.add_argument('--conceptual',action='store_true',help='experimental application novelty filter')
    evaluation.add_argument('--semantic',action='store_true',help='experimental directed analogy fallback')
    evaluation.add_argument('--validate-relations', action='store_true')
    evaluation.add_argument('--refine', action='store_true', help='validate and revise pairwise analogies')
    parser.add_argument('--wave-index')
    parser.add_argument('--wave',choices=['legacy','adaptive','energy','energy-parallel','controlled','cross'],default='legacy')
    parser.add_argument("--idle", action="store_true")
    parser.add_argument("--allow-atlas", action="store_true")
    args = parser.parse_args()
    if args.background:
        if not os.environ.get("THOUGHT_TOKEN"):
            parser.error("THOUGHT_TOKEN required")
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        command = [sys.executable, os.path.abspath(__file__),
                   *(arg for arg in sys.argv[1:] if arg != "--background")]
        instance = secrets.token_hex(16)
        child = subprocess.Popen(command, env=dict(os.environ, THOUGHT_INSTANCE=instance), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, creationflags=flags,
                                 start_new_session=os.name != "nt")
        try:
            for _ in range(50):
                if child.poll() is not None:
                    raise RuntimeError("start failed, run in foreground for diagnostics")
                try:
                    info = Client(timeout=.5).capabilities()
                    if info.get("instance") == instance:
                        print("Ready", info["pid"])
                        return
                except OSError:
                    pass
                time.sleep(.1)
            raise TimeoutError("startup timed out")
        except BaseException:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=5)
            raise
    if args.demo:
        from live_demo import fixture
        web = fixture()
    else:
        web = Memory.load(args.snapshot).view(layout=True)
    if (args.wave=="cross") != bool(args.wave_index):
        parser.error("--wave cross and --wave-index must be supplied together")
    index = None
    if args.wave_index:
        with open(args.wave_index,encoding="utf8") as source_file:
            index = json.load(source_file,object_pairs_hook=unique_fields)
    from local_model import LocalEvaluator
    from transfer import AnchoredEvaluator
    from causal import CausalEvaluator, LearningEvaluator
    from autonomy import AutonomousExplorer
    from exploration import GuardedExplorer
    from adaptive_memory import CachedMemory,WeightedMemory
    from semantic_memory import RoleMemory
    from discovery import DiscoveryEvaluator
    from conceptual import ConceptEvaluator
    from semantic import HybridEvaluator
    from refinement import RelationshipEvaluator
    runtime = Runtime(args.database,web,idle=args.idle,allow_atlas=args.allow_atlas,
                      factory=(AutonomousExplorer if args.autonomous_learn else
                               GuardedExplorer if args.explore_learn else
                               WeightedMemory if args.adaptive_learn else
                               CachedMemory if args.cached_learn else
                               RoleMemory if args.semantic_learn else
                               LearningEvaluator if args.learn else
                               CausalEvaluator if args.causal else
                               DiscoveryEvaluator if args.discover else
                               ConceptEvaluator if args.conceptual else
                               HybridEvaluator if args.semantic else
                               AnchoredEvaluator if args.refine else
                               RelationshipEvaluator if args.validate_relations else LocalEvaluator),
                      wave_mode=args.wave,wave_index=index)
    with Server(runtime, os.environ["THOUGHT_TOKEN"], int(os.getenv("THOUGHT_PORT","8176"))) as server:
        runtime.start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            runtime.close()


if __name__ == "__main__":
    main()
