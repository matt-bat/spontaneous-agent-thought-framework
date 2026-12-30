"""One process, one dedicated agent database and a policy-filtered base graph."""
import hashlib
import sqlite3
from pathlib import Path
import json
import secrets
import threading
import time

from local_model import LocalEvaluator
from thought_layer import Node, Link, Web
from worker import Halt, Limits, State, run_once, schedule


class Fault(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code
        super().__init__(code)


def string(value, limit=128):
    if type(value) is not str or not value.strip() or len(value) > limit:
        raise Fault(400, "invalid_text")
    value.encode("utf-8")
    return value


class Runtime:
    def __init__(self, database, base, *, guard=None, factory=LocalEvaluator,
                 limits=Limits(), idle=False, allow_atlas=False, wave_mode='legacy', wave_index=None):
        if wave_mode not in ("legacy","adaptive","energy","energy-parallel","controlled","cross"):
            raise ValueError("unknown wave profile")
        self.wave_mode = wave_mode
        self.wave_index = wave_index
        self.allow_atlas = allow_atlas
        self.state, self.base = State(database), base
        self.guard = guard or (lambda path: True)
        self.factory, self.limits, self.idle = factory, limits, idle
        self.stop, self.wake = threading.Event(), threading.Event()
        self.lock = threading.RLock()
        self.active = {}
        self.last = time.monotonic()
        self.threads = []
        self.lease = None
        with self.state.write() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY, request_key TEXT UNIQUE, focus TEXT,
                status TEXT, receipt TEXT, created REAL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS observations(
                id TEXT PRIMARY KEY, request_key TEXT UNIQUE, text TEXT,
                related TEXT, source TEXT)""")

        if wave_mode == "cross":
            from adaptive_wave import prepare
            prepare(self.view(),self.guard,wave_mode,wave_index)

    def view(self):
        with self.state.write() as db:
            rows = db.execute("SELECT id,text,related FROM observations ORDER BY id").fetchall()
        if not rows:
            return self.base
        nodes = list(self.base.nodes.values())
        links = [e for a in self.base.nodes for b, _, e in self.base.edges.get(a, ()) if a < b]
        for key, text, parent in rows:
            if parent in self.base.nodes:
                nodes.append(Node(key, key, parent, self.base.nodes[parent].xyz, text=text))
                links.append(Link(key, parent, key))
        return Web(nodes, links)

    def atlas(self):
        if not self.allow_atlas:
            raise Fault(403, "atlas_disabled")
        from memory_viewer import serialize
        from memory import arrange
        from worker import reinforced
        web = self.view()
        if len(web.nodes) > 256:
            raise Fault(413, "atlas_too_large")
        denied = [k for k in web.nodes if self.guard((k,)) is not True]
        links = [edge for a in web.nodes for b,_,edge in web.edges.get(a,())
                 if a < b and self.guard((a,b)) is True and self.guard((b,a)) is True]
        visible = Web(list(web.nodes.values()),links,deny_ids=denied)
        if not visible.nodes:
            raise Fault(404, "no_visible_nodes")
        adjusted = reinforced(visible,self.state.recent(visible,self.guard))
        from adaptive_wave import prepare
        layout = arrange(adjusted) if self.wave_mode == "legacy" else prepare(adjusted,self.guard,self.wave_mode,self.wave_index)
        result = serialize(layout)
        if len(json.dumps(result)) > 1000000:
            raise Fault(413, "atlas_too_large")
        return result

    def activity(self):
        self.last = time.monotonic()
        return {"ok": True}

    def observe(self, key, text, related, source):
        if self.wave_mode == "cross":
            raise Fault(409,"static_index")
        for value in (key, related, source):
            string(value)
        string(text, 1024)
        if len(text.encode()) > 2048:
            raise Fault(413, "text_too_large")
        if related not in self.base.nodes or self.guard((related,)) is not True:
            raise Fault(404, "unknown_placement")
        with self.state.write() as db:
            old = db.execute("SELECT id,text,related,source FROM observations WHERE request_key=?",
                             (key,)).fetchone()
            if old:
                if old[1:] != (text, related, source):
                    raise Fault(409, "key_conflict")
                return {"id": old[0]}
            if db.execute("SELECT count(*) FROM observations").fetchone()[0] >= 128:
                raise Fault(429, "observation_limit")
            oid = "obs-" + secrets.token_hex(12)
            db.execute("INSERT INTO observations VALUES(?,?,?,?,?)", (oid,key,text,related,source))
            return {"id": oid}

    def forget(self, oid):
        string(oid)
        with self.lock, self.state.write() as db:
            if not db.execute("DELETE FROM observations WHERE id=?", (oid,)).rowcount:
                raise Fault(404, "unknown_observation")
            db.execute("UPDATE worker SET owner='',expires=0")
            for event in self.active.values():
                event.set()
            db.execute("DELETE FROM jobs WHERE focus=?", (oid,))
            for run, raw in db.execute("SELECT run,proposal FROM inbox").fetchall():
                if oid in json.loads(raw)["evidence"]:
                    db.execute("DELETE FROM feedback WHERE run=?", (run,))
                    db.execute("DELETE FROM inbox WHERE run=?", (run,))
            self.activity()
        return {"deleted": True}

    def submit(self, key, focus):
        string(key)
        with self.lock:
            if focus is not None:
                string(focus)
                if focus not in self.view().nodes or self.guard((focus,)) is not True:
                    raise Fault(404, "unknown_focus")
            with self.state.write() as db:
                now = time.time()
                db.execute("DELETE FROM jobs WHERE created<? AND status NOT IN ('queued','running')",
                           (now-86400,))
                old = db.execute("SELECT id,focus FROM jobs WHERE request_key=?", (key,)).fetchone()
                if old:
                    if old[1] != focus:
                        raise Fault(409, "key_conflict")
                    return {"id": old[0]}
                if db.execute("SELECT paused FROM worker").fetchone()[0]:
                    raise Fault(409, "paused")
                if db.execute("SELECT count(*) FROM jobs WHERE status='queued'").fetchone()[0] >= 8:
                    raise Fault(429, "queue_full")
                rid = secrets.token_hex(16)
                db.execute("INSERT INTO jobs VALUES(?,?,?,'queued',NULL,?)", (rid,key,focus,now))
            self.activity()
            self.wake.set()
            return {"id": rid}

    def status(self, rid, cancel=False):
        with self.lock, self.state.write() as db:
            row = db.execute("SELECT status,receipt FROM jobs WHERE id=?", (rid,)).fetchone()
            if not row:
                raise Fault(404, "unknown_run")
            status, receipt = row
            if cancel and status in ("queued", "running"):
                if rid in self.active:
                    self.active[rid].set()
                db.execute("UPDATE jobs SET status='cancelled' WHERE id=?", (rid,))
                status = "cancelled"
            return {"id": rid, "status": status, **json.loads(receipt or "{}")}

    def step(self):
        with self.lock, self.state.write() as db:
            db.execute("UPDATE jobs SET status='expired' WHERE status='queued' AND created<?",
                       (time.time() - self.limits.seconds,))
            row = db.execute("SELECT id,focus FROM jobs WHERE status='queued' ORDER BY rowid LIMIT 1").fetchone()
            if not row or self.stop.is_set():
                return False
            rid, focus = row
            db.execute("UPDATE jobs SET status='running' WHERE id=?", (rid,))
            event = self.active[rid] = threading.Event()

        def commit(db, result):
            receipt = {k: result[k] for k in ("reason","calls","reserved","reported","duplicates")}
            receipt["proposal"] = result["id"]
            if event.is_set() or not db.execute(
                    "UPDATE jobs SET status=?,receipt=? WHERE id=? AND status='running'",
                    (result["status"],json.dumps(receipt),rid)).rowcount:
                raise Halt("cancelled")
        try:
            run_once(self.view(), self.guard, self.state, limits=self.limits, focus=focus,
                     stop=event, evaluator_factory=self.factory, commit=commit,wave_mode=self.wave_mode,wave_index=self.wave_index)
        except Exception as exc:
            reason = str(exc) if type(exc) is Halt else type(exc).__name__
            with self.state.write() as db:
                db.execute("UPDATE jobs SET status=?,receipt=? WHERE id=? AND status='running'",
                           ("halted" if isinstance(exc, Halt) else "failed",
                            json.dumps({"reason": reason}),rid))
        finally:
            with self.lock:
                self.active.pop(rid, None)
        return True

    def start(self):
        if self.lease is not None or self.stop.is_set():
            raise RuntimeError("runtime already used")
        # The OS releases this separate SQLite file lock even after a process crash.
        lease = sqlite3.connect(str(Path(self.state.path).resolve()) + ".service-lock",
                                timeout=0, check_same_thread=False)
        try:
            lease.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            lease.close()
            raise RuntimeError("database already served or unavailable") from exc
        self.lease = lease
        with self.state.write() as db:
            db.execute("UPDATE worker SET owner='', expires=0")
            db.execute("UPDATE jobs SET status='interrupted' WHERE status IN ('queued','running')")
        def loop():
            while not self.stop.is_set():
                if not self.step():
                    self.wake.wait(1)
                    self.wake.clear()
        def background():
            schedule(self.state, lambda: (self.view(), self.guard),
                     lambda: time.monotonic()-self.last, self.stop, lambda result: None,
                     enabled=True, limits=self.limits, evaluator_factory=self.factory,wave_mode=self.wave_mode,wave_index=self.wave_index)
        for target in ([loop,background] if self.idle else [loop]):
            thread = threading.Thread(target=target, daemon=True)
            self.threads.append(thread)
            thread.start()

    def close(self):
        self.stop.set()
        self.wake.set()
        with self.lock:
            for event in self.active.values():
                event.set()
        for thread in self.threads:
            thread.join(2)
        if self.lease is not None:
            with self.state.write() as db:
                db.execute("UPDATE worker SET owner='', expires=0")
            self.lease.close()
            self.lease = None
