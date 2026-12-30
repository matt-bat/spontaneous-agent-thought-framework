"""Bounded synchronous 3D energy transport with path-local authorization."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from math import dist, fsum
from multiprocessing import get_context
from statistics import median
from threading import Lock

from adaptive_wave import AdaptiveWeb, TUNED

_pool = None
_lock = Lock()


def _transport(rows):
    # Only numeric packets cross the process boundary.
    results = []
    for share, distance, scale, confidence in rows:
        transmitted = share * (.2 + .8 * confidence) / (1 + .2 * distance / scale + .05 * distance)
        results.append((share - transmitted, transmitted * .25, transmitted * .75))
    return results


def _advance(rows, parallel):
    global _pool
    if not parallel or len(rows) < 256:
        return _transport(rows)
    with _lock:
        if _pool is None:
            _pool = ProcessPoolExecutor(2, mp_context=get_context("spawn"))
    mid = len(rows) // 2
    return [v for batch in _pool.map(_transport, (rows[:mid], rows[mid:])) for v in batch]


@dataclass
class Pulse:
    activation: dict = field(default_factory=dict)
    credit: dict = field(default_factory=dict)
    fronts: list = field(default_factory=list)
    absorbed: float = 0.
    stopped: float = 0.
    pruned: float = 0.
    checks: int = 0
    stop_reason: str = 'depth'

    @property
    def accounted(self):
        return fsum(self.activation.values()) + self.absorbed + self.stopped + self.pruned


class EnergyWeb(AdaptiveWeb):
    def __init__(self, base, *, parallel=False):
        super().__init__(base, TUNED)
        self.parallel = parallel
        self.routes = {}
        for key in self.nodes:
            strengths = {}
            for dest, _, edge in self.edges.get(key, ()):
                strengths[dest] = max(strengths.get(dest, 0.), edge.confidence)
            self.routes[key] = [(d, dist(self.nodes[key].xyz, self.nodes[d].xyz), strengths[d])
                                for d in sorted(strengths)]

    def _halt(self, report, previous, arrivals):
        return None

    def pulse(self, paths, guard, *, depth=4, width=256, limit=8192):
        for value, cap in ((depth, 12), (width, 1024), (limit, 65536)):
            if type(value) is not int or not 1 <= value <= cap:
                raise ValueError("invalid wave bound")
        report = Pulse()
        roots = sorted({tuple(p) for p in paths if p and all(k in self.nodes for k in p)})
        roots = [p for p in roots if all(guard(p[:i]) is True for i in range(1,len(p)+1))]
        if not roots:
            return report
        front = [(1 / len(roots), p, None) for p in roots[:width]]
        report.pruned = 1 - len(front) / len(roots)
        for _ in range(depth):
            limited = False
            previous = report.credit.copy()
            rows, metadata = [], []
            for energy, path, first in front:
                routes = self.routes[path[-1]]
                # Never split over a partially scanned neighborhood.
                if len(routes) > limit - report.checks:
                    limited = True
                    report.pruned += energy
                    continue
                report.checks += len(routes)
                valid = [(d,r,c) for d,r,c in routes
                         if d not in path and guard((*path,d)) is True]
                if not valid:
                    report.stopped += energy
                    continue
                scale = max(1e-8, median(r for _,r,_ in valid))
                for d,r,c in valid:
                    rows.append((energy / len(valid), r, scale, c))
                    metadata.append(((*path,d), first or (path,d)))
            front = []
            for (path, first), (loss, deposit, residual) in zip(
                    metadata, _advance(rows, self.parallel), strict=True):
                report.absorbed += loss
                dest = path[-1]
                report.activation[dest] = report.activation.get(dest,0.) + deposit
                report.credit[first] = report.credit.get(first,0.) + deposit
                front.append((residual,path,first))
            if not front:
                report.stop_reason = 'limit' if limited else 'exhausted'
                break
            front.sort(key=lambda item: (-item[0],item[1]))
            report.pruned += fsum(e for e,_,_ in front[width:])
            del front[width:]
            report.fronts.append(fsum(e for e,_,_ in front))
            reason = self._halt(report, previous, metadata)
            if reason:
                report.stop_reason = reason
                break
        report.stopped += fsum(e for e,_,_ in front)
        return report

    def wave(self, paths, guard, *, temperature=1., seed_mode=False):
        paths = list(paths)
        pulse = self.pulse(paths, guard)
        # Keep each source's prior, including when sources share a target.
        weights = {}
        for path in sorted({p for p,_ in pulse.credit}):
            prior = super().wave([path],guard,temperature=temperature,seed_mode=seed_mode)
            for hit, prob in prior.items():
                if hit in pulse.credit:
                    weights[hit] = prob * pulse.credit[hit]
        total = fsum(weights.values())
        return {hit:w/total for hit,w in weights.items()} if total else {}



class ControlledWeb(EnergyWeb):
    """Spend additional hops only while the active front warrants them."""
    def _halt(self, report, previous, arrivals):
        if report.fronts[-1] < .035:
            return 'low_energy'
        if not previous:
            return None
        # Total variation of first-step credit before and after this hop.
        old, new = fsum(previous.values()), fsum(report.credit.values())
        shift = .5 * fsum(abs(v/new - previous[k]/old) for k,v in report.credit.items())
        collisions = 1 - len({path[-1] for path,_ in arrivals}) / len(arrivals)
        pressure = min(1., len(arrivals)/128)
        # Single-route corridors have no competing choices to converge.
        if len(previous)>1 and shift <= .008 + .025*collisions + .02*pressure:
            return 'stable'
        return None

    def pulse(self, paths, guard, *, depth=6, width=256, limit=8192):
        return super().pulse(paths,guard,depth=depth,width=width,limit=limit)
