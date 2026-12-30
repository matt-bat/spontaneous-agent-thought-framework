"""New domains, no changes to settings after evaluation."""
import argparse
import json
from pathlib import Path
from random import Random
import tempfile
from threading import Event

from adaptive_wave import AdaptiveWeb, Profile, TUNED
from local_model import LocalEvaluator
from memory import arrange
from wave_cross import CrossWave, encode, redact_topics, scores
from wave_transfer import semantic_graph
from wave_study import allow
from worker import Budget, Limits, State

NEW = {
    "pool":[
        "A bakery combines orders into a single delivery to cut transport costs.",
        "A museum groups visitors into a shared tour to reduce staffing costs.",
        "A warehouse bundles small parcels into larger shipments to save on transport.",
        "A university combines small classes to reduce the number of lecturers needed.",
        "A farm pools small orders to reduce shipping fees.",
        "A hotel sends a single shuttle for several guests to save fuel."],
    "inspect":[
        "A bakery samples each batch for quality before putting loaves on sale.",
        "A museum checks each exhibit for damage before opening the doors.",
        "A warehouse inspects incoming products for defects before storage.",
        "A university checks a sample of graded papers for errors before releasing marks.",
        "A farm inspects fruit for damage before packing.",
        "A hotel checks rooms for faults before new guests arrive."],
    "reuse":[
        "A bakery reuses leftover bread as an ingredient in pudding to reduce waste.",
        "A museum repurposes old display cases for new exhibits instead of discarding them.",
        "A warehouse reuses returned cartons for shipments to reduce packaging waste.",
        "A university repurposes discarded desks for art projects to reduce waste.",
        "A farm turns leftover stalks into compost rather than discarding them.",
        "A hotel converts worn linen into cleaning cloths to reduce waste."],
    "forecast":[
        "A bakery predicts demand using historical sales to plan tomorrow's production.",
        "A museum estimates visitor numbers using attendance history to plan staffing.",
        "A warehouse forecasts demand from historical orders to plan inventory.",
        "A university estimates enrollment from past registrations to plan lecture space.",
        "A farm predicts water demand from historical rainfall to plan irrigation.",
        "A hotel estimates occupancy from past bookings to plan staffing."],
    "divert":[
        "A bakery redirects customers to a second counter when a queue grows.",
        "A museum redirects crowds to alternative galleries when an exhibit becomes busy.",
        "A warehouse routes shipments to another loading dock when the main dock is congested.",
        "A university sends students to an overflow hall when the main room fills.",
        "A farm diverts excess water into another channel when the main ditch fills.",
        "A hotel directs guests to a second reception desk when the lobby is crowded."],
    "incentives":[
        "A bakery offers discounts late in the day to encourage purchases during quiet periods.",
        "A museum lowers weekday prices to shift visits away from weekends.",
        "A warehouse discounts off-peak delivery slots to encourage customers to reschedule.",
        "A university subsidizes evening meals to shift demand away from midday.",
        "A farm offers lower prices for weekday pickup to avoid Saturday crowds.",
        "A hotel discounts winter stays to attract guests outside peak season."]
}


def evaluate(texts, gold, g, affinity):
    modes = {"legacy":arrange(g),"adaptive":AdaptiveWeb(g,TUNED),
             "weighted":AdaptiveWeb(g,Profile(0,0,0)),
             "semantic_only":CrossWave(g,affinity,Profile(0,0,0),32),
             "matched_no_space":CrossWave(g,affinity,Profile(0,0,0),8),
             "cross":CrossWave(g,affinity,Profile(8,8,0),8)}
    rows = {}
    for a in texts:
        hits = {b for b,_,_ in g.edges[a]}
        top = max(sorted(hits),key=lambda b:affinity[tuple(sorted((a,b)))])
        row = {"top1":int(gold[top]==gold[a]),
               "uniform":sum(gold[b]==gold[a] for b in hits)/len(hits)}
        for mode,view in modes.items():
            row[mode] = sum(p for k,p in view.probabilities([a],allow).items() if gold[k]==gold[a])
        rows[a] = row
    return rows


def run(items):
    entries = [(k,t) for k,group in items.items() for t in group]
    Random(250).shuffle(entries)
    texts = {f"f{i:02d}":t for i,(_,t) in enumerate(entries)}
    gold = dict(zip(texts,[k for k,_ in entries]))
    with tempfile.TemporaryDirectory() as temp:
        state = State(Path(temp)/"local.db")
        limits = Limits(tokens=50000,daily=50000,calls=12,seconds=180)
        model = LocalEvaluator(Budget(state,state.claim(limits,False),limits,Event()),[])
        g = semantic_graph(texts,encode(texts,model))
        affinity = scores(g,encode(redact_topics(texts),model))
        rows = evaluate(texts,gold,g,affinity)
        avg = {k:sum(r[k] for r in rows.values())/len(rows) for k in next(iter(rows.values()))}
        print(avg)
        return {"rows":rows,"mean":avg,"labels":gold,"tokens":model.budget.reported,
                "edges":[[a,b,e.confidence,affinity[a,b]] for a in texts
                         for b,_,e in g.edges[a] if a<b]}


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    with args.output.open("x") as file:
        json.dump(run(NEW),file,indent=2)
