"""Temporary local demo using synthetic data and an explicitly scripted evaluator."""
from pathlib import Path
from tempfile import TemporaryDirectory

from cognition import Decision, generate
from demo import NODES, LINKS, allow_fixture, consider
from journal import Journal
from memory import Memory


class Script:
    def consider(self, request):
        ids = tuple(f.id for f in request.facts)
        note, question = consider(ids)
        return Decision(note, ids, question, "Simulation required.")


def run(directory):
    file = Path(directory) / "fixture.json"
    Memory(NODES, LINKS).save(file)
    graph = Memory.load(file).view(layout=True)
    journal = Journal(directory)
    return generate(graph, allow_fixture, Script(), seed=17, focus="kiln",
                    record=lambda i, note: journal.append("demo", i, note))


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        decisions = run(directory)
        print((Path(directory) / "notes.jsonl").read_text(encoding="utf-8"))
        print(decisions[-1].candidate)
