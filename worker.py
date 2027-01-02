"""One private SQLite state file per local agent. No automatic startup."""
import hashlib
import http.client
import math
import json
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, replace
from collections import Counter
from thought_layer import Web
from threading import Event

from cognition import generate
from adaptive_wave import prepare
from local_model import LocalEvaluator, local_post


class Halt(RuntimeError):
    pass


@dataclass(frozen=True)
class Limits:
    tokens: int = 16384
    daily: int = 65536
    calls: int = 8
    seconds: int = 90
    cycles: int = 4
    idle: int = 900
    cooldown: int = 3600

    def __post_init__(self):
        if any(type(n) is not int or n < 1 for n in asdict(self).values()) or self.cycles > 6:
            raise ValueError("invalid limits")


def fingerprint(web, evidence):
    records = [(k, web.nodes[k].concept, web.nodes[k].parent, web.nodes[k].text)
               for k in evidence]
    return hashlib.sha256(json.dumps(records).encode()).hexdigest()


def reinforced(web, ratings):
    """Bounded, reversible recall adjustment. A visit never counts as feedback."""
    counts, votes = Counter(), Counter()
    for item in ratings:
        if item["rating"] in ("useful", "dismissed"):
            for key in set(item["decision"]["evidence"]):
                counts[key] += 1
                votes[key] += 1 if item["rating"] == "useful" else -1
    if not counts:
        return web
    nodes = [replace(n, recall=max(0., min(1., n.recall + .15*votes[k]/(2+counts[k]))))
             for k, n in web.nodes.items()]
    links = [edge for a in web.nodes for b, _, edge in web.edges.get(a, ()) if a < b]
    return Web(nodes, links)


class State:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = path, clock
        with self.write() as db:
            db.execute("CREATE TABLE IF NOT EXISTS usage(day INTEGER PRIMARY KEY, tokens INTEGER)")
            db.execute("""CREATE TABLE IF NOT EXISTS worker(
                id INTEGER PRIMARY KEY, owner TEXT, expires REAL, next_run REAL, paused INTEGER)""")
            db.execute("INSERT OR IGNORE INTO worker VALUES(1,'',0,0,0)")
            db.execute("""CREATE TABLE IF NOT EXISTS inbox(
                run TEXT PRIMARY KEY, scope TEXT, created REAL, proposal TEXT)""")

            db.execute("""CREATE TABLE IF NOT EXISTS feedback(
                run TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, rating TEXT)""")
            db.execute("CREATE INDEX IF NOT EXISTS recent ON inbox(created DESC)")
            from mechanism_store import install
            install(db)

    @contextmanager
    def write(self):
        with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def pause(self, paused=True):
        with self.write() as db:
            if paused:
                db.execute("UPDATE worker SET paused=1, owner='', expires=0")
            else:
                db.execute("UPDATE worker SET paused=0")

    def ready(self):
        with self.write() as db:
            now = self.clock()
            return bool(db.execute("SELECT 1 FROM worker WHERE paused=0 AND expires<=? AND next_run<=?",
                                   (now, now)).fetchone())

    def claim(self, limits, scheduled):
        owner = secrets.token_hex(16)
        with self.write() as db:
            now = self.clock()
            next_run = now + limits.cooldown if scheduled else 0
            changed = db.execute("""UPDATE worker SET owner=?, expires=?, next_run=max(next_run,?)
                WHERE paused=0 AND expires<=? AND (?=0 OR next_run<=?)""",
                                 (owner, now+limits.seconds, next_run, now, int(scheduled), now))
            if not changed.rowcount:
                raise Halt("paused, busy or cooling down")
        return owner

    def usage(self):
        with self.write() as db:
            row = db.execute("SELECT tokens FROM usage WHERE day=?",
                             (int(self.clock() // 86400),)).fetchone()
            return row[0] if row else 0

    def recent(self, web, guard):
        """Only return current, authorized evidence from this private agent store."""
        with self.write() as db:
            from mechanism_store import records
            rules=records(db)
            rows = db.execute("""SELECT run,proposal,fingerprint,rating,parent FROM inbox
                JOIN feedback USING(run) LEFT JOIN mechanism_use ON child=run WHERE created>=?
                ORDER BY created DESC,inbox.rowid DESC LIMIT 256""",
                              (self.clock()-604800,)).fetchall()
        current = []
        for run, raw, digest, rating, parent in rows:
            if parent and (parent not in rules or not rules[parent].visible(web,guard)):
                continue
            decision = json.loads(raw)
            ids = tuple(decision["evidence"])
            if (all(k in web.nodes and guard((k,)) is True for k in ids)
                    and all(guard(ids[:i]) is True for i in range(1, len(ids)+1))
                    and fingerprint(web, ids) == digest):
                current.append(dict(id=run, decision=decision, rating=rating))
                if len(current) == 16:
                    break
        return current

    def rate(self, run, rating, web, guard):
        if rating not in ("useful", "dismissed", "duplicate", None):
            raise ValueError("unknown feedback")
        if not any(row["id"] == run for row in self.recent(web, guard)):
            raise LookupError("proposal unavailable")
        with self.write() as db:
            db.execute("UPDATE feedback SET rating=? WHERE run=?", (rating, run))

class Budget:
    def __init__(self, state, owner, limits, stop):
        self.state, self.owner, self.limits, self.stop = state, owner, limits, stop
        self.deadline = time.monotonic() + limits.seconds
        self.calls = self.tokens = self.reported = 0

    def remaining(self):
        value = self.deadline - time.monotonic()
        if value <= 0 or self.stop.is_set():
            raise Halt("expired or cancelled")
        return value

    def check(self):
        self.remaining()
        with self.state.write() as db:
            self.verify(db)

    def verify(self, db):
        self.remaining()
        if not db.execute("SELECT 1 FROM worker WHERE owner=? AND paused=0 AND expires>?",
                          (self.owner, self.state.clock())).fetchone():
            raise Halt("lease revoked")

    def reserve(self, amount):
        if type(amount) is not int or amount <= 0:
            raise ValueError("invalid reservation")
        if self.calls >= self.limits.calls or self.tokens + amount > self.limits.tokens:
            raise Halt("run limit")
        with self.state.write() as db:
            self.verify(db)
            day = int(self.state.clock() // 86400)
            db.execute("INSERT OR IGNORE INTO usage VALUES(?,0)", (day,))
            if not db.execute("UPDATE usage SET tokens=tokens+? WHERE day=? AND tokens+?<=?",
                              (amount, day, amount, self.limits.daily)).rowcount:
                raise Halt("daily limit")
        self.calls += 1
        self.tokens += amount


def run_once(web, guard, state, *, limits=Limits(), stop=None, scheduled=False,
             focus=None, seed=None, post=local_post, threshold=0.74,
             evaluator_factory=LocalEvaluator, commit=None, wave_mode='legacy', wave_index=None):
    owner = state.claim(limits, scheduled)
    budget = Budget(state, owner, limits, stop or Event())
    try:
        budget.check()
        allowed = sorted(k for k in web.nodes if guard((k,)) is True)
        sources = {k: web.nodes[k].text for k in allowed}
        scope = hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()
        if len(sources) > 256 or any(len(v.encode()) > 2048 for v in sources.values()):
            raise Halt("local comparison corpus too large")
        recent = state.recent(web, guard)
        web = prepare(reinforced(web, recent),guard,wave_mode,wave_index)
        if wave_mode != "legacy":
            sources = {k:text for k,text in sources.items() if k in web.nodes}
            recent = state.recent(web, guard)
            budget.check()
        past = [item["decision"]["candidate"] for item in recent]

        def checked_post(route, data, timeout):
            if any(guard((k,)) is not True for k in sources):
                raise Halt("policy changed")
            budget.check()
            return post(route, data, min(timeout, budget.remaining()))

        model = evaluator_factory(budget, past, sources=sources.values(), post=checked_post,
                               threshold=threshold)
        if getattr(model,"learning_enabled",False) is True:
            model.bind_store(state,web,guard)
        def permitted(path):
            budget.remaining()
            return all(k in sources for k in path) and guard(path) is True
        decisions = generate(web, permitted, model, seed=secrets.randbits(64) if seed is None else seed,
                             focus=focus, cycles=limits.cycles)
        proposal = decisions[-1] if decisions and decisions[-1].candidate else None
        with state.write() as db:
            budget.verify(db)
            if proposal:
                parent=getattr(model,"used_run",None)
                if parent:
                    model.verify_rule(db)
                    db.execute("INSERT INTO mechanism_use VALUES(?,?)",(owner,parent))
                if not permitted(proposal.evidence):
                    raise Halt("policy changed")
                db.execute("INSERT INTO inbox VALUES(?,?,?,?)",
                           (owner, scope, state.clock(), json.dumps(asdict(proposal))))
                db.execute("INSERT INTO feedback VALUES(?,?,NULL)",
                           (owner, fingerprint(web, proposal.evidence)))
            result = {"id": owner if proposal else None,
                      "status": "accepted" if proposal else "abstained",
                      "reason": None if proposal else getattr(model, "reason", "no_candidate"),
                      "match": getattr(model, "match", None),
                      "similarity": getattr(model, "similarity", None),
                      "decision": asdict(proposal) if proposal else None,
                      "duplicates": getattr(model, "duplicates", 0),
                      "calls": budget.calls, "reserved": budget.tokens, "reported": budget.reported}
            if getattr(type(model),"explore",False) is True:
                model.save_visits(db)
            if commit is not None:
                commit(db, result)
        return result
    finally:
        with state.write() as db:
            db.execute("UPDATE worker SET owner='', expires=0 WHERE owner=?", (owner,))


def schedule(state, load_view, idle_seconds, stop, on_result, *, enabled=False,
             limits=Limits(), poll=15, post=local_post, threshold=0.74,
             evaluator_factory=LocalEvaluator, wave_mode='legacy', wave_index=None):
    """Blocking opt-in worker. Caller supplies trusted idle measurement and scoped graph."""
    if enabled is not True:
        return
    if not 0 < poll <= 3600:
        raise ValueError("invalid poll")
    class Activity:
        def is_set(self):
            if stop.is_set():
                return True
            elapsed = idle_seconds()
            return (type(elapsed) not in (float, int) or not math.isfinite(elapsed)
                    or elapsed < limits.idle or stop.is_set())

    activity = Activity()
    while not stop.is_set():
        result = None
        try:
            if not activity.is_set() and state.ready():
                if state.usage() + 2048 > limits.daily:
                    raise Halt("daily limit")
                web, guard = load_view()
                result = run_once(web, guard, state, limits=limits, scheduled=True,
                                  stop=activity, post=post, threshold=threshold,
                                  evaluator_factory=evaluator_factory,wave_mode=wave_mode,wave_index=wave_index)
        except Halt as exc:
            result = {"status": "halted", "reason": str(exc), "daily_reserved": state.usage()}
        except (OSError, http.client.HTTPException, ValueError, RuntimeError) as exc:
            result = {"status": "error", "reason": type(exc).__name__}
        if result is not None and not activity.is_set():
            on_result(result)
        delay = poll
        if result and result.get("reason") == "daily limit":
            delay = max(poll, 86400 - state.clock() % 86400)
        stop.wait(delay)
