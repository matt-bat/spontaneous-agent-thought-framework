"""Opt-in local integration check. Uses fictional observations and temporary state."""
from pathlib import Path
from tempfile import TemporaryDirectory

from thought_layer import Node, Link, Web
from worker import State, run_once


def fixture():
    return Web([Node("cooldown", "kiln", None, (0,0,0),
                     text="A kiln operator staggers restarts to avoid spikes in power demand."),
                Node("retries", "build", None, (1,0,0),
                     text="A server crashes because all clients retry at the same time.")],
               [Link("cooldown", "retries", "synthetic")])


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        state = State(Path(tmp) / "demo.db")
        for _ in range(2):
            print(run_once(fixture(), lambda path: True, state, focus="cooldown", seed=7))
