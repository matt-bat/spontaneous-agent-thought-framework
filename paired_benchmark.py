"""Compare one-hop selection using shared live model decisions, one per directed edge."""
import argparse
import csv
import hashlib
import json
import random
import tempfile
import time
from pathlib import Path
from threading import Event

from benchmark import graphs, FACTS, MODES
from cognition import Fact, Request
from local_model import LocalEvaluator
from worker import State, Limits, Budget


def distributions():
    return {m:{k:g.probabilities([k],lambda path:True) for k in FACTS}
            for m,g in graphs().items()}


def draw(weights, seed):
    return random.Random(seed).choices(list(weights),list(weights.values()))[0]


def collect(file):
    dist = distributions()
    pairs = sorted({(a,b) for mode in dist.values() for a in mode for b in mode[a]})
    random.Random(1701).shuffle(pairs)
    limits = Limits(tokens=5632, daily=5632*len(pairs),calls=2,cycles=1,seconds=60)
    with tempfile.TemporaryDirectory() as tmp, file.open("x",encoding="utf8") as out:
        state = State(Path(tmp)/"trial.db")
        for a,b in pairs:
            owner = state.claim(limits,False)
            budget = Budget(state,owner,limits,Event())
            model = LocalEvaluator(budget,[],sources=FACTS.values(),experimental=True)
            row = dict(facts=[a,b],accepted=False)
            start = time.monotonic()
            try:
                reply = model.consider(Request(tuple(Fact(k,FACTS[k]) for k in (a,b)),()))
                if reply.candidate and not reply.contradiction:
                    row.update(accepted=True,question=reply.candidate,uncertainty=reply.uncertainty)
                else:
                    row["reason"] = model.reason
            except (ValueError,RuntimeError,OSError) as exc:
                row["error"] = type(exc).__name__
            finally:
                with state.write() as db:
                    db.execute("UPDATE worker SET owner='',expires=0 WHERE owner=?",(owner,))
            row.update(seconds=round(time.monotonic()-start,3),tokens=budget.reported,
                       calls=budget.calls,reserved=budget.tokens)
            out.write(json.dumps(row)+"\n")
            out.flush()


def attach_review(rows, path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        records = list(csv.DictReader(f))
    by_id = {(r["origin"],r["target"]): r for r in records}
    if len(by_id) != len(records) or set(by_id) != {tuple(r["facts"]) for r in rows}:
        raise ValueError("review does not cover these trials")
    for row in rows:
        score = by_id[tuple(row["facts"])]
        if score["question_sha256"] != hashlib.sha256(row.get("question","").encode()).hexdigest():
            raise ValueError("review belongs to a different question")
        numbers = [score["mechanism"],score["testability"]]
        if row["accepted"]:
            if not all(n in ("0","1","2") for n in numbers):
                raise ValueError("missing review score")
        elif any(numbers):
            raise ValueError("cannot rate rejected output")
        row.update(useful=numbers == ["2","2"],review=score)
    return rows


def report(rows):
    dist = distributions()
    lookup = {tuple(r["facts"]):r for r in rows}
    expected = {(a,b) for mode in dist.values() for a in mode for b in mode[a]}
    if len(lookup) != len(rows) or set(lookup) != expected:
        raise ValueError("expected one live result per directed pair")
    paths = {m:[(a,draw(dist[m][a],seed)) for a in FACTS for seed in range(100)] for m in MODES}
    metrics = {"different_choices":sum(len(set(t)) > 1 for t in zip(*paths.values())),
               "wave_vs_weighted":sum(a!=b for a,b in zip(paths["wave"],paths["weighted"]))}
    for mode in MODES:
        def expectation(field):
            return sum(p*lookup[a,b][field] for a in FACTS for b,p in dist[mode][a].items())/len(FACTS)
        metrics[mode] = {"expected_acceptance":expectation("accepted"),
                         "simulated_passes":sum(lookup[path]["accepted"] for path in paths[mode]),
                         "expected_reported_tokens":expectation("tokens")}
        if all("useful" in r for r in rows):
            metrics[mode]["expected_useful"] = expectation("useful")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--report-only",action="store_true")
    parser.add_argument("--review",type=Path)
    args = parser.parse_args()
    if not args.report_only:
        collect(args.output)
    rows = [json.loads(s) for s in args.output.read_text().splitlines()]
    if args.review:
        attach_review(rows,args.review)
    print(json.dumps(report(rows),indent=2))
