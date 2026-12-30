"""Offline reference profile. Only use synthetic, already scoped coordinates."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import dist, exp, isfinite
from random import Random


@dataclass(frozen=True)
class Node:
    id: str
    concept: str
    parent: str | None
    xyz: tuple[float, float, float]
    recall: float = 0.5
    text: str = ""


@dataclass(frozen=True)
class Link:
    a: str
    b: str
    evidence: str
    confidence: float = 1.0


def identifier(value):
    return isinstance(value, str) and bool(value.strip())


def number(value):
    return type(value) in (int, float) and isfinite(value)


def length(similarity, recall):
    return 1 + 10 * (1 - 0.6 * similarity - 0.4 * recall)


class Web:
    """Filter before deriving adjacency, counts or distance rankings."""

    def __init__(self, nodes, links, *, deny_concepts=(), deny_ids=()):
        raw = {}
        for n in nodes:
            if (not identifier(n.id) or n.id in raw or not identifier(n.concept)
                    or (n.parent is not None and not identifier(n.parent))
                    or not isinstance(n.xyz, tuple) or len(n.xyz) != 3
                    or not all(map(number, n.xyz))
                    or not isinstance(n.text, str) or not number(n.recall) or not 0 <= n.recall <= 1):
                raise ValueError("invalid node")
            raw[n.id] = n

        roots = {}
        denied = set(deny_ids)
        concepts = set(deny_concepts)
        for key in raw:
            path = []
            seen = set()
            cur = key
            while cur is not None and cur not in roots:
                if cur in seen or cur not in raw:
                    raise ValueError("invalid parent forest")
                seen.add(cur)
                path.append(cur)
                cur = raw[cur].parent
            for item in reversed(path):
                parent = raw[item].parent
                roots[item] = roots[parent] if parent is not None else item
                if parent in denied or raw[item].concept in concepts:
                    denied.add(item)

        self.nodes = {k: v for k, v in raw.items() if k not in denied}
        self.edges = defaultdict(list)
        counts = Counter()
        evidence = set()
        for edge in links:
            a, b = edge.a, edge.b
            if (a not in raw or b not in raw or a == b
                    or not identifier(edge.evidence) or edge.evidence in evidence
                    or not number(edge.confidence) or not 0 <= edge.confidence <= 1):
                raise ValueError("invalid link")
            evidence.add(edge.evidence)
            if a in denied or b in denied:
                continue
            pair = tuple(sorted((roots[a], roots[b])))
            if pair[0] != pair[1]:
                counts[pair] += 1
            self.edges[a].append((b, pair, edge))
            self.edges[b].append((a, pair, edge))

        size = len({roots[k] for k in self.nodes})
        low = 0 if len(counts) < size * (size - 1) // 2 else min(counts.values(), default=0)
        high = max(counts.values(), default=0)
        self.sim = {k: (v - low) / (high - low) if high > low else 0.5
                    for k, v in counts.items()}

    def _arrival_scores(self, hits, seed_mode):
        cutoff = min(h[0] for h in hits.values()) + 2
        return {key: -hit[0] / 12 for key,hit in hits.items() if seed_mode or hit[0] <= cutoff}

    def probabilities(self, path, guard, *, temperature=1.0, seed_mode=False):
        result = self.wave([tuple(path)], guard, temperature=temperature, seed_mode=seed_mode)
        return {dest: value for (_, dest), value in result.items()}

    def wave(self, paths, guard, *, temperature=1.0, seed_mode=False):
        """Merge arrivals before applying one window and one probability distribution."""
        if not number(temperature) or temperature <= 0:
            raise ValueError("temperature must be positive")
        hits = {}
        for path in paths:
            if not path or any(k not in self.nodes for k in path):
                continue
            origin = self.nodes[path[-1]]
            for dest, pair, edge in self.edges.get(origin.id, ()):
                if len(path) > 1 and dest == path[-2]:
                    continue
                if guard((*path, dest)) is not True:
                    continue
                arrival = dist(origin.xyz, self.nodes[dest].xyz)
                hit = (arrival, -edge.confidence, edge.evidence, pair, path)
                if (seed_mode or arrival <= 12) and (dest not in hits or hit < hits[dest]):
                    hits[dest] = hit
        if not hits:
            return {}
        arrivals = self._arrival_scores(hits, seed_mode)
        scores = {}
        for dest in sorted(hits):
            arrival, negative_confidence, _, pair, path = hits[dest]
            origin = self.nodes[path[-1]]
            visits = Counter(path)
            if dest not in arrivals:
                continue
            s = self.sim.get(pair, 0.5)
            recall = self.nodes[dest].recall
            target = length(s, (origin.recall + recall) / 2)
            scores[path, dest] = (s + recall - negative_confidence + 1 / (1 + visits[dest])
                            - target / 11 + arrivals[dest] - int(dest in path[-3:]))
        peak = max(scores.values())
        weights = {k: exp((v - peak) / temperature) for k, v in scores.items()}
        total = sum(weights.values())
        return {k: 0.95 * w / total + 0.05 / len(weights) for k, w in weights.items()}


def replay(web, focus, consider, guard, *, seed=0, cycles=6):
    """Trusted fixture callbacks only. Return synthetic notes, never execute actions."""
    if type(cycles) is not int or not 1 <= cycles <= 6:
        raise ValueError("expected 1..6 cycles")
    notes = []
    if focus not in web.nodes or guard((focus,)) is not True:
        return notes, None
    rng = Random(seed)
    path = [focus]
    for _ in range(cycles):
        probabilities = web.probabilities(path, guard)
        if not probabilities:
            break
        path.extend(rng.choices(list(probabilities), list(probabilities.values())))
        note, candidate = consider(tuple(path))
        notes.append(note)
        if candidate:
            return notes, candidate
    return notes, None


