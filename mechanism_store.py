"""Reviewer-controlled records, scoped to one State and live authorized evidence."""
import json
import re
from dataclasses import dataclass
from worker import fingerprint
from local_model import normalized


def install(db):
    db.execute("""CREATE TABLE IF NOT EXISTS route_visits(
        digest TEXT PRIMARY KEY, attempts INTEGER, last_seen REAL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS mechanism_vectors(
        run TEXT PRIMARY KEY, version TEXT NOT NULL, digest TEXT NOT NULL, vector TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS mechanisms(
        run TEXT PRIMARY KEY, triggers TEXT NOT NULL, principle TEXT NOT NULL,
        reviewed REAL NOT NULL)""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS evict_mechanism AFTER DELETE ON mechanisms
        BEGIN DELETE FROM mechanism_vectors WHERE run=OLD.run; END""")
    db.execute("""CREATE TABLE IF NOT EXISTS mechanism_use(
        child TEXT PRIMARY KEY, parent TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS parent_use ON mechanism_use(parent)")
    db.execute("""CREATE TRIGGER IF NOT EXISTS remove_rule AFTER DELETE ON inbox
        BEGIN DELETE FROM mechanisms WHERE run=OLD.run;
        DELETE FROM mechanism_use WHERE child=OLD.run; END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS unrate_rule AFTER UPDATE OF rating ON feedback
        WHEN NEW.rating IS NOT 'useful' BEGIN DELETE FROM mechanisms WHERE run=OLD.run; END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS invalidate_children AFTER DELETE ON mechanisms
        BEGIN
          DELETE FROM feedback WHERE run IN (SELECT child FROM mechanism_use WHERE parent=OLD.run);
          DELETE FROM inbox WHERE run IN (SELECT child FROM mechanism_use WHERE parent=OLD.run);
          DELETE FROM mechanism_use WHERE parent=OLD.run;
        END""")


@dataclass(frozen=True)
class Record:
    run: str
    triggers: tuple
    principle: str
    reviewed: float
    evidence: tuple
    digest: str

    def visible(self,web,guard):
        ids=self.evidence
        return (all(k in web.nodes and guard((k,)) is True for k in ids)
                and all(guard(ids[:i]) is True for i in range(1,len(ids)+1))
                and fingerprint(web,ids)==self.digest)


def records(db):
    rows=db.execute("""SELECT m.run,m.triggers,m.principle,m.reviewed,i.proposal,f.fingerprint
        FROM mechanisms m JOIN inbox i USING(run) JOIN feedback f USING(run)
        WHERE f.rating='useful' ORDER BY m.reviewed DESC,m.run LIMIT 128""")
    return {run:Record(run,tuple(json.loads(triggers)),principle,reviewed,
            tuple(json.loads(raw)["evidence"]),digest)
            for run,triggers,principle,reviewed,raw,digest in rows}


def approve(state,web,guard,run,triggers,principle):
    if (type(triggers)!=list or not 1<=len(triggers)<=5 or any(
            type(t)!=str or not re.fullmatch(r"[a-zA-Z][a-zA-Z -]{2,39}",t.strip()) for t in triggers)
            or type(principle)!=str or not 10<=len(principle.strip())<=160 or not principle.isprintable()):
        raise ValueError("invalid mechanism")
    keys=sorted(set(normalized(t) for t in triggers))
    if not any(x["id"]==run and x["rating"]=="useful" for x in state.recent(web,guard)):
        raise LookupError("review requires a current useful proposal")
    with state.write() as db:
        if db.execute("SELECT 1 FROM mechanism_use WHERE child=?",(run,)).fetchone():
            raise ValueError("derived proposals cannot train themselves")
        if db.execute("SELECT count(*) FROM mechanisms").fetchone()[0]>=128:
            raise ValueError("mechanism limit")
        if db.execute("SELECT 1 FROM mechanisms WHERE run=?",(run,)).fetchone():
            raise ValueError("already approved")
        db.execute("INSERT INTO mechanisms VALUES(?,?,?,?)",
                   (run,json.dumps(keys),principle.strip(),state.clock()))
        item=records(db).get(run)
        if not item or not item.visible(web,guard):
            raise LookupError("stale evidence")


def revoke(state,run):
    with state.write() as db:
        return db.execute("DELETE FROM mechanisms WHERE run=?",(run,)).rowcount==1


def retrieve(state,web,guard,source):
    with state.write() as db:
        options=list(records(db).values())
    def score(item):
        return max((len(t) for t in item.triggers if re.search(
            r"\b"+re.escape(t)+r"\b",normalized(source))),default=0)
    return max((r for r in options if score(r) and r.visible(web,guard)),key=score,default=None)
