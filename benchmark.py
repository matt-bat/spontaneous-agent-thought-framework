"""Small paired, synthetic Ollama trial. One independent consideration per run."""
import argparse
import json
import random
import statistics
import tempfile
import time
from pathlib import Path
from threading import Event

from cognition import generate
from local_model import LocalEvaluator
from memory import arrange
from thought_layer import Node, Link, Web
from worker import Budget, Limits, State

FACTS = {
    "kiln": "A kiln operator staggers restarts to avoid spikes in power demand.",
    "server": "A server crashes because all clients retry at the same time.",
    "orchard": "Orchard workers rotate picking routes to spread foot traffic across the soil.",
    "library": "Library readers wait in long lines when all book loans expire on Friday.",
    "train": "Train operators adjust departure intervals to reduce platform crowding.",
    "clinic": "Clinic staff reserve time slots for unexpected arrivals during busy mornings.",
}
MODES = ("uniform", "weighted", "wave")
SEEDS = (7, 19)


class Uniform(Web):
    def wave(self, paths, guard, **kwargs):
        if len(paths) != 1:
            raise ValueError("one origin required")
        path, = paths
        dest = sorted({k for k, _, _ in self.edges.get(path[-1], ())
                       if guard((*path, k)) is True and k not in path[-2:]})
        return {(path,k): 1/len(dest) for k in dest}


def graphs():
    names = list(FACTS)
    recalls = [.75,.45,.60,.70,.50,.65]
    nodes = [Node(k,k,None,(0,0,0),r,text=FACTS[k]) for k,r in zip(names,recalls)]
    links = [Link(names[i],names[j],str(i)+"-"+str(j), .55 + .1*((i+j)%5))
             for i in range(6) for j in range(i) if (i-j) != 3]
    return {"uniform":Uniform(nodes,links), "weighted":Web(nodes,links),
            "wave":arrange(Web(nodes,links))}


def trial(state, graph, mode, start, seed, experimental=False):
    limits = Limits(tokens=5632, daily=202752, calls=2, cycles=1, seconds=60)
    owner = state.claim(limits,False)
    budget = Budget(state,owner,limits,Event())
    result = dict(mode=mode, start=start, seed=seed, accepted=False)
    class RecordedEvaluator(LocalEvaluator):
        def consider(self,request):
            result["facts"] = [f.id for f in request.facts]
            return super().consider(request)
    model = RecordedEvaluator(budget, [], sources=FACTS.values(),experimental=experimental)
    then = time.monotonic()
    try:
        decisions = generate(graph,lambda path: True,model,seed=seed,focus=start,cycles=1)
        if decisions and decisions[-1].candidate:
            result.update(accepted=True, question=decisions[-1].candidate,
                          uncertainty=decisions[-1].uncertainty)
        else:
            result["reason"] = model.reason
    except (OSError, RuntimeError, ValueError) as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc)[:90]
    finally:
        result.update(seconds=round(time.monotonic()-then,3), tokens=budget.reported,
                      reserved=budget.tokens, calls=budget.calls)
        with state.write() as db:
            db.execute("UPDATE worker SET owner='',expires=0 WHERE owner=?", (owner,))
    return result


def summary(rows):
    report = {}
    for mode in MODES:
        sample = [r for r in rows if r["mode"] == mode]
        accepted = [r for r in sample if r["accepted"]]
        if sample:
            report[mode] = dict(runs=len(sample),accepted=len(accepted),
                unique_questions=len({r["question"].casefold() for r in accepted}),
                distinct_pairs=len({tuple(sorted(r["facts"])) for r in accepted}),
                errors=sum("error" in r for r in sample), tokens=sum(r["tokens"] for r in sample),
                median_seconds=round(statistics.median(r["seconds"] for r in sample),3))
    return report


def main(output,experimental=False):
    views = graphs()
    rng = random.Random(1701)
    rows = []
    with tempfile.TemporaryDirectory() as temp, output.open("x",encoding="utf8") as out:
        state = State(Path(temp)/"benchmark.db")
        for start in FACTS:
            for seed in SEEDS:
                for mode in rng.sample(MODES,len(MODES)):
                    row = trial(state,views[mode],mode,start,seed,experimental)
                    rows.append(row)
                    out.write(json.dumps(row)+"\n")
                    out.flush()
                    if len(rows) == 3 and all("error" in r for r in rows):
                        raise RuntimeError("No successful model requests. Inspect output before retrying.")
    print(json.dumps(summary(rows),indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--experimental",action="store_true")
    main(**vars(parser.parse_args()))
