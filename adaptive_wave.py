"""Experimental topology-aware 3D layout and local wave attenuation."""
from dataclasses import dataclass, replace
from math import sqrt, isfinite
from random import Random
from statistics import median
from thought_layer import Web


@dataclass(frozen=True)
class Profile:
    steps: int
    strength: float
    overlap: float

    def __post_init__(self):
        if type(self.steps) is not int or not 0 <= self.steps <= 32:
            raise ValueError("invalid diffusion iterations")
        if not all(type(x) in (int,float) and isfinite(x) and 0 <= x <= 32
                   for x in (self.strength,self.overlap)):
            raise ValueError("invalid gain")


def adjacency(web):
    adj = {k:{} for k in sorted(web.nodes)}
    for a in adj:
        for b,_,edge in web.edges.get(a,()):
            adj[a][b] = max(adj[a].get(b,0), .25 + .75*edge.confidence)
    return adj


def diffuse(adj, steps):
    """Lazy symmetric graph diffusion from fixed random positions in three axes."""
    rng = Random(93)
    keys = sorted(adj)
    degree = {a:sum(adj[a][b] for b in sorted(adj[a])) or 1 for a in keys}
    root = {a:sqrt(degree[a]) for a in keys}
    norm = sum(degree.values()) or 1
    matrix = {a:[(b,adj[a][b]/(root[a]*root[b])) for b in sorted(adj[a])] for a in keys}
    axes = []
    for _ in range(3):
        v = {a:rng.uniform(-1,1) for a in keys}
        for _ in range(steps):
            v = {a:.5*(v[a]+sum(w*v[b] for b,w in matrix[a])) for a in keys}
            # Remove the stationary component and keep each axis independent.
            offset = sum(v[a]*root[a] for a in keys)/norm
            for a in keys:
                v[a] -= offset*root[a]
            for prev in axes:
                dot = sum(v[a]*prev[a] for a in keys)
                for a in keys:
                    v[a] -= dot*prev[a]
            length = sqrt(sum(x*x for x in v.values()))
            if length < 1e-12:
                v = dict.fromkeys(keys,0.)
                break
            v = {a:x/length for a,x in v.items()}
        axes.append(v)
    coords = {a:tuple(v[a]/root[a] for v in axes) for a in keys}
    radius = max((sqrt(sum(x*x for x in xyz)) for xyz in coords.values()),default=0) or 1
    return {a:tuple(5*x/radius for x in xyz) for a,xyz in coords.items()}


class AdaptiveWeb(Web):
    """Use a soft, local arrival scale while keeping the original hard safety gates."""
    def __init__(self, base, profile):
        self.profile = profile
        adj = adjacency(base)
        self.neighbors = {k:set(adj[k]) for k in adj}
        positions = diffuse(adj,profile.steps) if profile.steps else dict.fromkeys(adj,(0.,0.,0.))
        nodes = [replace(base.nodes[k],xyz=positions[k]) for k in adj]
        links = [e for a in adj for b,_,e in base.edges.get(a,()) if a < b]
        super().__init__(nodes,links)

    def wave(self,paths,guard,*,temperature=1.,seed_mode=False):
        probabilities = super().wave(paths,guard,temperature=temperature,seed_mode=seed_mode)
        if seed_mode:
            return probabilities
        fresh = {hit:prob for hit,prob in probabilities.items() if hit[1] not in hit[0]}
        if not fresh or len(fresh) == len(probabilities):
            return probabilities
        # Renormalize the remaining probabilities, including their exploration share.
        total = sum(fresh.values())
        return {hit:p/total for hit,p in fresh.items()}

    def _arrival_scores(self, hits, seed_mode):
        distances = [h[0] for h in hits.values()]
        scale = median(distances)
        result = {}
        for dest,(distance,_,_,_,path) in hits.items():
            left,right = self.neighbors[path[-1]],self.neighbors[dest]
            overlap = len(left & right) / sqrt(len(left)*len(right))
            spatial = min(3.,distance/scale) if scale > 1e-10 else 0.
            result[dest] = self.profile.overlap*overlap - self.profile.strength*spatial
        return result


# Frozen before evaluating test seeds 1001-1024.
TUNED = Profile(20,16,32)


def prepare(web, guard, mode, index=None):
    """Build after static access filtering. A path guard is still applied on every hop."""
    if mode == "legacy":
        return web
    if mode not in ("adaptive","energy","energy-parallel","controlled","cross"):
        raise ValueError("unknown wave profile")
    denied = {k for k in web.nodes if guard((k,)) is not True}
    links = [edge for a in web.nodes for b,_,edge in web.edges.get(a,())
             if a < b and a not in denied and b not in denied
             and guard((a,b)) is True and guard((b,a)) is True]
    visible = Web(list(web.nodes.values()),links,deny_ids=denied)
    if mode == "cross":
        from wave_cross import indexed
        if not isinstance(index,dict):
            raise ValueError("cross requires a matching index")
        return indexed(visible,index)
    if mode == "controlled":
        from energy_wave import ControlledWeb
        return ControlledWeb(visible)
    if mode in ("energy","energy-parallel"):
        from energy_wave import EnergyWeb
        return EnergyWeb(visible, parallel=mode=="energy-parallel")
    return AdaptiveWeb(visible,TUNED)
