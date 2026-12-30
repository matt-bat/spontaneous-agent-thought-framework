"""Independent synthetic cases. No mechanism labels sent to baseline."""
import json
import random
import tempfile
from pathlib import Path
from threading import Event
from worker import Budget, Limits, State
from cognition import Request, Fact
CASES = [
("Bakery ovens start at staggered times to avoid power spikes.","Warehouse chargers all start together and overload the grid."),
("Airport gates reserve capacity for delayed flights.","Hospital beds fill up before emergency patients arrive."),
("Farmers rotate grazing areas to distribute wear.","Factory workers repeatedly use the same tools causing uneven wear."),
("Printers batch small jobs to cut setup time.","Laboratory technicians waste time setting up individual tests."),
("Networks use backup links to prevent outages.","Water pumps fail and interrupt irrigation."),
("Fire crews isolate sections to prevent damage from spreading.","Computer failures spread between connected services."),
("Traffic lights adjust timing based on measured queues.","Restaurant managers see long queues during lunch."),
("Airlines stagger check-in slots to reduce crowding.","Museum visitors arrive together and cause crowding."),
("Clinics reserve appointments for urgent cases.","Hotels turn away unexpected guests when rooms fill up."),
("Servers rotate requests across disks to spread wear.","Delivery vans suffer uneven wear from repeated use."),
("Kitchens batch orders to reduce setup costs.","Factories pay high setup costs for individual orders."),
("Hospitals use backup generators to maintain power.","Schools lose internet access when a single router fails."),
("Orchards rotate harvest routes to distribute wear.","Libraries display maps of historic rivers."),
("Trains stagger departures to avoid crowding.","Potters choose blue glaze for decorative bowls."),
("Stores reserve stock for emergencies.","Astronomers record the color of distant stars."),
("Factories batch orders to reduce setup costs.","Gardens contain red flowers near the entrance.")]
FRESH = [
("Cinemas stagger screenings to avoid crowding.","Stadium fans arrive together and cause crowding at gates."),
("Cafes reserve tables for walk-ins.","Shelters turn away unexpected visitors when beds fill up."),
("Drivers rotate tires to distribute wear.","Engineers observe uneven wear across machine bearings."),
("Accountants batch invoices to reduce setup costs.","Publishers waste setup time printing individual orders."),
("Ferries use backup engines to avoid outages.","Clinics lose power when generators fail."),
("Buildings isolate rooms to prevent fire spreading.","Servers experience failures that spread between services."),
("Shops adjust staffing based on queue length.","Banks have long queues at lunchtime."),
("Hotels stagger checkout times to prevent crowding.","Students leave together causing crowding on buses."),
("Hospitals reserve beds for unexpected patients.","Artists paint sunsets using orange pigments."),
("Airlines rotate crews to distribute wear.","Bakers decorate cakes with cherries.")]
CHECK = [
("Theaters stagger performances to prevent crowding.","Passengers arrive together causing crowding at stations."),
("Restaurants reserve seats for unexpected visitors.","Campgrounds turn away unexpected campers when sites fill up."),
("Crews rotate vehicles to distribute wear.","Workshops report uneven wear on drills."),
("Offices batch print jobs to reduce setup time.","Bakeries lose setup time preparing individual orders."),
("Hospitals use backup generators to prevent outages.","Factories lose production when motors fail."),
("Networks isolate devices to limit spreading faults.","Nurseries report diseases that spread between plants."),
("Airports adjust staffing based on queues.","Pharmacies face long queues after work."),
("Ferries stagger departures to avoid crowding.","Schools dismiss classes together causing crowding in corridors."),
("Markets reserve supplies for emergencies.","Choirs rehearse songs before concerts."),
("Farmers rotate grazing areas to reduce wear.","Writers publish essays about history.")]
def run(fresh=False, anchored=False, structured=False):
    from refinement import RefinedEvaluator
    cases = FRESH if fresh else CASES
    if fresh:
        from transfer import TransferEvaluator as RefinedEvaluator
    filename = "docs/quality-fresh.jsonl" if fresh else "docs/quality-live.jsonl"
    if anchored:
        from transfer import AnchoredEvaluator as RefinedEvaluator
        cases,filename = CHECK,"docs/quality-check.jsonl"
    if structured:
        from structured import StructuredEvaluator as RefinedEvaluator
        cases,filename = CHECK,'docs/quality-structured.jsonl'
    limits=Limits(tokens=16384,daily=16384*len(cases),calls=8,cycles=1,seconds=90)
    with tempfile.TemporaryDirectory() as tmp, open(filename,"a",encoding="utf8") as out:
        state=State(Path(tmp)/"trial.db")
        for i in random.Random(112).sample(range(len(cases)),len(cases)):
            if i in [json.loads(line)["case"] for line in Path(out.name).read_text().splitlines()]:
                continue
            owner=state.claim(limits,False)
            budget=Budget(state,owner,limits,Event())
            req=Request(tuple(Fact(k,t) for k,t in zip(("source","target"),cases[i])),())
            model=RefinedEvaluator(budget,[],sources=cases[i])
            try:
                error = None
                try:
                    model.consider(req)
                except ValueError as exc:
                    error = str(exc)
                row=dict(case=i,reason=model.reason if not model.arms["D"] else None,error=error,arms=model.arms,calls=budget.calls,tokens=budget.reported)
                out.write(json.dumps(row)+"\n")
                out.flush()
            finally:
                with state.write() as db:
                    db.execute("UPDATE worker SET owner='',expires=0 WHERE owner=?",(owner,))
if __name__=="__main__":
    run()
    run(fresh=True)
    run(anchored=True)
    run(structured=True)

