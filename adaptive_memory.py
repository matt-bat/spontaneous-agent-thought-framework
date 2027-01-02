"""Persistent approved-mechanism embeddings and bounded feedback weighting."""
import hashlib
import http.client
import json
import math
from semantic_memory import RoleMemory,embed,pick
from mechanism_store import records
from worker import Halt,fingerprint
from local_model import unit


def revision(timeout):
    # Ollama model tags can move. Unidentified versions never share cached vectors.
    conn=http.client.HTTPConnection("127.0.0.1",11434,timeout=min(3,timeout))
    try:
        conn.request("GET","/api/tags")
        response=conn.getresponse()
        if response.status==200:
            for item in json.loads(response.read(1000000))["models"]:
                digest=item.get("digest")
                if item.get("name")=="all-minilm:22m" and isinstance(digest,str) and digest:
                    return "all-minilm:22m:v1:"+digest
    except (OSError,http.client.HTTPException,ValueError,KeyError,TypeError,AttributeError):
        pass
    finally:
        conn.close()
    return None


def key(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read_vector(raw):
    try:
        v=json.loads(raw)
        unit(v)
        if abs(math.hypot(*v)-1)<1e-6:
            return v
    except (ValueError,TypeError,OverflowError):
        pass
    return None


def weights(db,options,web,guard,now,affinity=None):
    # Positive and negative reviewed uses only. Effective sample weight halves monthly.
    counts={r.run:[0.,0.] for r in options}
    rows=db.execute("""SELECT u.parent,i.proposal,f.fingerprint,f.rating,i.created
        FROM mechanism_use u JOIN inbox i ON i.run=u.child JOIN feedback f ON f.run=u.child
        WHERE f.rating IN ('useful','dismissed','duplicate')
        ORDER BY i.created DESC,i.rowid DESC LIMIT 1024""")
    for parent,raw,digest,rating,created in rows:
        if parent not in counts:
            continue
        ids=tuple(json.loads(raw)["evidence"])
        if (not all(k in web.nodes and guard((k,)) is True for k in ids)
                or not all(guard(ids[:i]) is True for i in range(1,len(ids)+1))
                or fingerprint(web,ids)!=digest):
            continue
        factor=affinity(web.nodes[ids[-1]].text) if affinity else 1.0
        counts[parent][int(rating!="useful")]+=factor*2**(-max(0,now-created)/(30*86400))
    return {run:(2+pos)/(4+pos+neg) for run,(pos,neg) in counts.items()}


class CachedMemory(RoleMemory):
    weighted=False
    def context(self,target):
        return None

    resolve_revision=staticmethod(revision)

    def select_rule(self,source,target):
        self.scores={"hits":0,"misses":0}
        state,web,guard=self.store
        budget=self.budget
        budget.check()
        with state.write() as db:
            options=[r for r in records(db).values() if r.visible(web,guard)]
            if not options:
                return None
        version=self.resolve_revision(budget.remaining())
        with state.write() as db:
            budget.verify(db)
            cache={run:(digest,raw) for run,digest,raw in db.execute(
                "SELECT run,digest,vector FROM mechanism_vectors WHERE version=?",(version,))}
        texts=[r.principle+" "+" ".join(r.triggers) for r in options]
        vectors=[]
        for r,text in zip(options,texts):
            digest,raw=cache.get(r.run,(None,None))
            vectors.append(read_vector(raw) if digest==key(text) else None)
        missing=[i for i,v in enumerate(vectors) if v is None]
        self.scores.update(hits=len(options)-len(missing),misses=len(missing))
        def fallback():
            from mechanism_store import retrieve
            self.scores["fallback"]=True
            return retrieve(state,web,guard,source)

        available=budget.limits.tokens-budget.tokens
        if budget.calls+2>budget.limits.calls or any(len(t.encode())>480 for t in (source,target)):
            return fallback()
        warming=512*(2+len(missing))+2048>available
        if warming:
            # Reserve half the remaining run for ordinary generation and novelty.
            count=min(available//1024,(available-2048)//512)
            if not version or count<1 or not missing:
                return fallback()
            missing=missing[:count]
            fresh=embed(self,[texts[i] for i in missing])
            dimension=len(fresh[0])
        else:
            s,t,*fresh=embed(self,[source,target]+[texts[i] for i in missing])
            dimension=len(s)
        if version and self.resolve_revision(budget.remaining())!=version:
            raise Halt("embedding model changed")
        for i,v in zip(missing,fresh,strict=True):
            vectors[i]=v
        invalid=[r.run for r,v in zip(options,vectors) if v is not None and len(v)!=dimension]
        if invalid:
            with state.write() as db:
                budget.verify(db)
                db.executemany("DELETE FROM mechanism_vectors WHERE run=? AND version=?",
                               [(run,version) for run in invalid])
            raise Halt("invalid cached dimension, retry next cycle")
        with state.write() as db:
            budget.verify(db)
            live=records(db)
            if any(live.get(r.run)!=r or not r.visible(web,guard) for r in options):
                raise Halt("mechanism eligibility changed")

            if version:
                db.executemany("INSERT OR REPLACE INTO mechanism_vectors VALUES(?,?,?,?)",
                    [(options[i].run,version,key(texts[i]),json.dumps(vectors[i])) for i in missing])
            confidence=weights(db,options,web,guard,state.clock(),self.context(target)) if self.weighted and not warming else {}
        if warming:
            self.scores["warmed"]=len(missing)
            return fallback()
        selected,scores=pick(source,target,options,[s,t,*vectors],confidence=confidence)
        self.scores.update(scores)
        if selected:
            self.scores["confidence"]=confidence.get(selected.run,.5)
        return selected


class WeightedMemory(CachedMemory):
    weighted=True
