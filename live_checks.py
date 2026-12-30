"""Explicit live checks, never included in offline discovery."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Timer

from live_demo import fixture
from local_model import LocalEvaluator
from worker import Budget, Limits, State, schedule, run_once


def main(directory):
    state = State(directory / "similarity.sqlite3")
    limits = Limits()
    budget = Budget(state, state.claim(limits, False), limits, Event())
    model = LocalEvaluator(budget, ["Stagger server retries to prevent a traffic spike."])
    for text, expected in [
        ("Stagger server retries to prevent a traffic spike.", False),
        ("Prevent traffic spikes by staggering server retries.", False),
        ("Would insulating the kiln reduce heat loss?", True)
    ]:
        actual = model.novel(text)
        print("novel =", actual, text)
        if actual != expected:
            raise AssertionError("semantic check failed")

    for text in ("Do not stagger server retries to prevent a traffic spike.",
                 "Can server retries be staggered to avoid a traffic surge?",
                 "Spread out server retries to avoid a sudden burst of traffic."):
        if model.novel(text) or model.match != "uncertain":
            raise AssertionError("ambiguous similarity should abstain")
        print(model.match, round(model.similarity, 3))

    demo = State(directory / "demo.sqlite3")
    first = run_once(fixture(), lambda p: True, demo, focus="cooldown", seed=7)
    print("first:", first)
    if not first["decision"]:
        raise AssertionError("controlled live proposal missing")
    demo.rate(first["id"], "useful", fixture(), lambda p: True)
    demo = State(directory / "demo.sqlite3")
    if demo.recent(fixture(), lambda p: True)[0]["rating"] != "useful":
        raise AssertionError("rating did not survive reopening")
    repeat = run_once(fixture(), lambda p: True, demo, focus="cooldown", seed=7)
    print("repeat:", repeat)
    if repeat["decision"] or not repeat["duplicates"]:
        raise AssertionError("duplicate was not detected")

    stop = Event()
    results = []
    def receive(result):
        results.append(result)
        print("scheduled:", result)
        stop.set()
    timeout = Timer(100, stop.set)
    timeout.start()
    try:
        schedule(State(directory / "worker.sqlite3"), lambda: (fixture(), lambda path: True),
                 lambda: 1000, stop, receive, enabled=True, poll=0.1)
    finally:
        timeout.cancel()
    if len(results) != 1 or not results[0].get("reported") or "decision" not in results[0]:
        raise AssertionError("scheduled inference did not complete")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        main(Path(tmp))
