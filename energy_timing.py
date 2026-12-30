"""Measure warmed pulse latency on paired starts, including process transfers."""
from statistics import median
from time import perf_counter
from energy_wave import EnergyWeb
from wave_fixtures import fixture


if __name__ == "__main__":
    base,_ = fixture("hubs",5004,large=True)
    graphs = [EnergyWeb(base,parallel=p) for p in (False,True)]
    timings = [[],[]]
    for i in range(41):
        pulses = []
        for j in (i%2,1-i%2):
            start = perf_counter()
            pulses.append(graphs[j].pulse([("m%03d"%i,)],lambda p:True))
            elapsed = perf_counter()-start
            if i:
                timings[j].append(1000*elapsed)
        assert pulses[0] == pulses[1]
    print("Median ms serial / parallel", *map(median,timings))

