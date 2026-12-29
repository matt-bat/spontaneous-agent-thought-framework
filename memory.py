"""Versioned local snapshots. Store the source graph, derive scoped views separately."""
import json
import os
import tempfile
from dataclasses import asdict, dataclass, replace
from math import dist
from pathlib import Path
from random import Random

from thought_layer import Link, Node, Web, identifier, length


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


@dataclass(frozen=True)
class Memory:
    nodes: tuple[Node, ...]
    links: tuple[Link, ...]
    deny_ids: tuple[str, ...] = ()
    deny_concepts: tuple[str, ...] = ()

    def __post_init__(self):
        if not all(isinstance(v, tuple) for v in
                   (self.nodes, self.links, self.deny_ids, self.deny_concepts)):
            raise ValueError("expected immutable collections")
        if not all(map(identifier, self.deny_ids + self.deny_concepts)):
            raise ValueError("invalid policy")
        self.view()

    def view(self, *, layout=False):
        graph = Web(self.nodes, self.links, deny_ids=self.deny_ids,
                    deny_concepts=self.deny_concepts)
        return arrange(graph) if layout else graph

    def save(self, filename):
        target = Path(filename)
        payload = {"version": 1, **asdict(self)}
        data = json.dumps(payload, allow_nan=False, indent=2)
        tmp = tempfile.NamedTemporaryFile(dir=target.parent, delete=False)
        try:
            with tmp:
                tmp.write(data.encode("utf-8"))
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp.name, target)
        finally:
            Path(tmp.name).unlink(missing_ok=True)

    @classmethod
    def load(cls, filename):
        try:
            obj = json.loads(Path(filename).read_text(encoding="utf-8"),
                             object_pairs_hook=unique_fields)
            if (not isinstance(obj, dict) or set(obj) !=
                    {"version", "nodes", "links", "deny_ids", "deny_concepts"}
                    or type(obj["version"]) is not int or obj.pop("version") != 1
                    or any(type(v) is not list for v in obj.values())):
                raise ValueError("invalid snapshot schema")
            for n in obj["nodes"]:
                if not isinstance(n["xyz"], list):
                    raise ValueError("expected coordinate array")
                n["xyz"] = tuple(n["xyz"])
            return cls(tuple(Node(**n) for n in obj["nodes"]),
                       tuple(Link(**e) for e in obj["links"]),
                       tuple(obj["deny_ids"]), tuple(obj["deny_concepts"]))
        except (KeyError, TypeError, OverflowError, RecursionError) as exc:
            raise ValueError("invalid snapshot record") from exc


def arrange(web):
    """Fixed-step relaxation over authorized nodes, O(steps * (nodes + links))."""
    keys = sorted(web.nodes)
    rng = Random(42)
    pos = {k: [rng.uniform(-3, 3) for _ in range(3)] for k in keys}
    springs = []
    links = []
    for a in keys:
        node = web.nodes[a]
        if node.parent is not None:
            springs.append((a, node.parent, 1.0, 0.35))
        for b, pair, edge in sorted(web.edges.get(a, ()), key=lambda x: (x[0], x[2].evidence)):
            if a < b:
                links.append(edge)
                recall = (node.recall + web.nodes[b].recall) / 2
                springs.append((a, b, length(web.sim.get(pair, 0.5), recall), 1.0))
    for _ in range(60):
        for a, b, target, strength in springs:
            u, v = pos[a], pos[b]
            d = dist(u, v)
            if not d:
                continue
            for i in range(3):
                delta = (v[i] - u[i]) * (d - target) / d * strength * 0.12
                u[i] += delta
                v[i] -= delta
    return Web([replace(web.nodes[k], xyz=tuple(pos[k])) for k in keys], links)

def nested_view(web):
    """Readable authorized hierarchy. Parent references remain canonical on disk."""
    records = {k: dict(asdict(n), children=[]) for k, n in web.nodes.items()}
    roots = []
    associations = []
    for k in sorted(records):
        record = records[k]
        parent = record.pop("parent")
        (roots if parent is None else records[parent]["children"]).append(record)
        for dest, _, edge in web.edges.get(k, ()):
            if k < dest:
                associations.append(asdict(edge))
    return {"version": 1, "cells": roots, "links": associations}


def layout_error(web):
    """Mean absolute fractional deviation from requested edge lengths."""
    errors = []
    for a, node in web.nodes.items():
        for b, pair, _ in web.edges.get(a, ()):
            if a < b:
                other = web.nodes[b]
                target = length(web.sim.get(pair, 0.5), (node.recall + other.recall) / 2)
                errors.append(abs(dist(node.xyz, other.xyz) / target - 1))
    return sum(errors) / len(errors) if errors else 0.0
