"""Synthetic tasks for the propagation study. Labels never enter the retrieval code."""
from random import Random
from thought_layer import Web, Node, Link

FAMILIES = ("clustered","sparse","hubs","overlap")
DEV = tuple(range(101,109))
TEST = tuple(range(1001,1025))


def fixture(family, seed, *, large=False):
    """A labeled graph, with different sizes and noisy evidence for every seed."""
    rng = Random(seed)
    size = rng.choice([7,9,12])
    count = rng.choice([4,6,8])
    if large:
        size, count = 16, 10
    labels = [i for i in range(count) for _ in range(size)]
    rng.shuffle(labels)
    keys = ["m%03d" % i for i in range(len(labels))]
    gold = dict(zip(keys, labels))
    nodes = [Node(k,k,None,(0,0,0),rng.uniform(.25,.85)) for k in keys]
    hubs = set(rng.sample(keys,3))
    links = []
    for i,a in enumerate(keys):
        for b in keys[:i]:
            good = gold[a] == gold[b]
            inside, outside = {"clustered":(.78,.06),"sparse":(.38,.04),
                               "hubs":(.63,.04),"overlap":(.58,.115),
                               "null":(.15,.15)}[family]
            probability = inside if good else outside
            if family == "hubs" and (a in hubs or b in hubs):
                probability = max(probability,.32)
            if rng.random() < probability:
                confidence = rng.uniform(.35,.90)
                if good and family != "null":
                    confidence += .08
                links.append(Link(a,b,a+"-"+b,confidence))
    return Web(nodes,links),gold


# Separately authored, one sentence per observation. Family labels are scoring keys only.
TRANSFER = {
    "stagger": [
        "A kiln operator staggers restarts to limit peaks in electric power.",
        "A server spaces out retries to prevent a burst of simultaneous requests.",
        "A school assigns different arrival times to avoid a traffic spike.",
        "A clinic spreads appointments across the hour to smooth the waiting room load.",
        "An irrigation system offsets pump starts so peak water demand stays low."],
    "buffer": [
        "A clinic keeps spare appointments available for sudden emergencies.",
        "A factory stores a reserve of parts to survive unexpected shipping delays.",
        "A server holds extra memory in reserve for unexpected demand.",
        "A train timetable leaves spare minutes to absorb delays.",
        "An orchard maintains an emergency water supply for dry spells."],
    "feedback": [
        "A kiln controller adjusts power in response to measured temperature error.",
        "A server adjusts concurrency in response to measured latency.",
        "An irrigation system changes watering duration based on soil moisture readings.",
        "A train driver varies speed to correct deviations from the timetable.",
        "A clinic changes staffing levels based on measured waiting times."],
    "rotation": [
        "An orchard rotates picking paths to spread soil wear across rows.",
        "A server rotates assignments between disks to distribute wear.",
        "A factory alternates machines to distribute mechanical wear evenly.",
        "A clinic rotates difficult duties to distribute strain among nurses.",
        "A school rotates classroom duties to spread the workload fairly."],
    "batch": [
        "A kiln operator groups several orders into one firing to save setup energy.",
        "A server combines many writes into one transaction to reduce overhead.",
        "A school bundles small supply orders into a single shipment to save fees.",
        "A clinic groups similar tests into one laboratory run to save setup time.",
        "A factory groups similar parts to reduce machine changeovers."],
    "isolation": [
        "A server separates workloads so a single failure cannot interrupt other services.",
        "A train system separates power sections to contain local failures.",
        "An orchard uses firebreaks to prevent damage from spreading between rows.",
        "A factory separates production lines so a fault cannot stop the entire plant.",
        "An irrigation system isolates leaking sections so the remaining pipes work."],
    "redundancy": [
        "A server keeps a synchronized backup ready to take over after a failure.",
        "A clinic has a second power source if the main one fails.",
        "A train uses duplicate sensors so a single failure leaves a working backup.",
        "An orchard has a second pump to take over when the first stops.",
        "A school maintains an alternate communications channel if the usual one fails."],
    "prioritize": [
        "A clinic prioritizes patients with the most urgent symptoms.",
        "A server handles urgent requests before routine background jobs.",
        "A school ranks repairs by urgency and handles the most dangerous first.",
        "A factory moves orders with the nearest deadline to the front of the queue.",
        "An irrigation system serves the most water-stressed plants first."]
}
