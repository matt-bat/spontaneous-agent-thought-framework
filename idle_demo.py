"""Foreground worker for the two synthetic observations. No OS service is installed."""
import argparse
import json
import time
from pathlib import Path
from threading import Event

from live_demo import fixture
from worker import State, schedule


def allow_fixture(path):
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="private SQLite file for this demo only")
    parser.add_argument("command", choices=["watch", "activity", "pause", "resume", "list", "rate"])
    parser.add_argument("--enable", action="store_true", help="required to start idle scheduling")
    parser.add_argument("--id")
    parser.add_argument("--rating", choices=["useful", "dismissed", "duplicate", "clear"])
    args = parser.parse_args()
    if args.command == "watch" and not args.enable:
        parser.error("watch requires --enable")
    state = State(args.database)
    marker = args.database.with_name(args.database.name + ".activity")
    if args.command == "activity":
        marker.touch()
    elif args.command in ("pause", "resume"):
        state.pause(args.command == "pause")
    elif args.command == "rate":
        if not args.id or not args.rating:
            parser.error("rate requires --id and --rating")
        state.rate(args.id, None if args.rating == "clear" else args.rating,
                   fixture(), allow_fixture)
    elif args.command == "list":
        print(json.dumps({"daily_reserved": state.usage(),
                          "recent": state.recent(fixture(), allow_fixture)}, indent=2))
    else:
        marker.touch()
        stop = Event()
        def idle():
            return max(0, time.time() - marker.stat().st_mtime) if marker.exists() else 0
        try:
            schedule(state, lambda: (fixture(), allow_fixture), idle, stop,
                     lambda event: print(json.dumps(event), flush=True), enabled=True)
        except KeyboardInterrupt:
            stop.set()


if __name__ == "__main__":
    main()
