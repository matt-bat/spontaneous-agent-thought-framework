"""Local, advisory-only evaluation. No credentials, network or tool dispatch."""
from dataclasses import dataclass
from random import Random
from typing import Protocol

from thought_layer import identifier


@dataclass(frozen=True)
class Fact:
    id: str
    text: str


@dataclass(frozen=True)
class Request:
    facts: tuple[Fact, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class Decision:
    note: str
    evidence: tuple[str, ...]
    candidate: str | None = None
    uncertainty: str = ""
    contradiction: bool = False


class Evaluator(Protocol):
    def consider(self, request: Request) -> Decision: ...


def seeds(web, guard, rng, *, prior=None, visits=None, count=1):
    if type(count) is not int or count not in (1, 2):
        raise ValueError("expected one or two origins")
    visits = {} if visits is None else visits
    pool = [k for k in sorted(web.nodes) if guard((k,)) is True]
    if prior is not None and prior not in pool:
        return ()
    if prior is not None:
        pool = [k for k in pool if k != prior and guard((prior, k)) is True]
    if any(type(visits.get(k, 0)) is not int or visits.get(k, 0) < 0 for k in pool):
        raise ValueError("invalid visit count")
    neighbors = web.probabilities([prior], guard, seed_mode=True) if prior else {}
    chosen = []
    while pool and len(chosen) < count:
        rare = [1 / (1 + visits.get(k, 0)) for k in pool]
        near = [neighbors.get(k, 0) for k in pool]
        total, local = sum(rare), sum(near)
        weights = [0.1 / len(pool) + 0.2 * r / total + (0.7 * n / local if local else 0)
                   for r, n in zip(rare, near)]
        pick = rng.choices(pool, weights)[0]
        chosen.append(pick)
        pool.remove(pick)
    return tuple(chosen)


def validate(decision, path):
    if (type(decision) is not Decision or not identifier(decision.note)
            or type(decision.contradiction) is not bool
            or type(decision.evidence) is not tuple or not decision.evidence
            or not all(identifier(k) and k in path for k in decision.evidence)
            or not isinstance(decision.uncertainty, str)
            or (decision.candidate is not None and
                (not identifier(decision.candidate) or not identifier(decision.uncertainty)
                 or len(set(decision.evidence)) < 2))):
        raise ValueError("invalid evaluator response")


def generate(web, guard, evaluator: Evaluator, *, seed, prior=None, visits=None,
             count=1, cycles=6, focus=None, record=None):
    if type(cycles) is not int or not 1 <= cycles <= 6:
        raise ValueError("invalid cycle budget")
    rng = Random(seed)
    if focus is not None:
        if focus not in web.nodes or guard((focus,)) is not True:
            return ()
        origins = (focus,)
    elif callable(getattr(type(evaluator),"origins",None)):
        origins=evaluator.origins(web,guard,rng)
        if not origins:
            return ()
    else:
        origins = seeds(web, guard, rng, prior=prior, visits=visits, count=count)
    path, decisions = (), []
    for _ in range(cycles):
        paths = [path] if path else [(k,) for k in origins]
        weights = web.wave(paths, guard)
        if not weights:
            break
        if getattr(type(evaluator),"explore",False) is True:
            weights=evaluator.prioritize(weights)
        prefix, dest = rng.choices(list(weights), list(weights.values()))[0]
        path = (*prefix, dest)
        if guard(path) is not True:
            return ()
        if any(guard(path[:i]) is not True for i in range(1, len(path))):
            return ()
        request = Request(tuple(Fact(k, web.nodes[k].text) for k in path),
                          tuple(d.note for d in decisions))
        bind = getattr(evaluator, "bind_path_check", None)
        if callable(bind):
            bind(lambda path=path: all(guard(path[:i]) is True for i in range(1,len(path)+1)))
        try:
            decision = evaluator.consider(request)
        finally:
            if callable(bind):
                bind(None)
        validate(decision, path)
        if decision.contradiction or any(guard(path[:i]) is not True
                                         for i in range(1, len(path) + 1)):
            return ()
        if record is not None:
            record(len(decisions) + 1, decision.note)
        decisions.append(decision)
        if decision.candidate is not None:
            break
    return tuple(decisions)
