"""A byte-preserving one-to-one MCP stdio relay with optional activity signalling."""
from gateway_rules import Tracker, load_rules
import os
import queue
import subprocess
import sys
import threading

from thought_sdk import Client


def child_env():
    allowed = {"PATH","PATHEXT","SYSTEMROOT","WINDIR","COMSPEC","TEMP","TMP","HOME",
               "USERPROFILE","LOCALAPPDATA","LANG","LC_ALL","PYTHONUTF8"}
    return {k:v for k,v in os.environ.items() if k.upper() in allowed}


def activity(line):
    return Tracker({}).request(line)


def relay(command, rules=None):
    if not command or not os.path.isabs(command[0]) or command[0].lower().endswith((".bat",".cmd")):
        raise SystemExit("Provide an absolute downstream executable path after --")
    tracker = Tracker(rules or {})
    signals = queue.Queue(32)
    finished = threading.Event()
    def emit(data):
        try:
            signals.put_nowait(data)
        except queue.Full:
            pass

    child = subprocess.Popen(command, shell=False, env=child_env(), stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=None)

    def notify():
        while not finished.is_set() or not signals.empty():
            try:
                event = signals.get(timeout=.2)
            except queue.Empty:
                continue
            try:
                client = Client(timeout=.5)
                if event is True:
                    client.activity()
                else:
                    client.observe(**event)
            except Exception:
                # Optional telemetry never changes downstream execution or retries a tool.
                continue

    def send():
        try:
            while True:
                line = sys.stdin.buffer.readline(4194305)
                if not line or len(line) > 4194304 or not line.endswith(b"\n"):
                    break
                if tracker.request(line):
                    emit(True)
                child.stdin.write(line)
                child.stdin.flush()
        except (OSError, ValueError):
            pass
        finally:
            child.stdin.close()
            finished.set()

    def receive():
        try:
            partial = False
            while True:
                block = child.stdout.readline(4194305)
                if not block:
                    break
                sys.stdout.buffer.write(block)
                sys.stdout.buffer.flush()
                if rules and not partial and len(block) <= 4194304 and block.endswith(b"\n"):
                    event = tracker.response(block)
                    if event:
                        emit(event)
                partial = not block.endswith(b"\n")
        except OSError:
            pass
        finally:
            finished.set()

    threads = [threading.Thread(target=f,daemon=True) for f in (notify,send,receive)]
    try:
        for thread in threads:
            thread.start()
        finished.wait()
    finally:
        try:
            child.wait(timeout=2)
        except subprocess.TimeoutExpired:
            child.terminate()
            child.wait(timeout=3)
        threads[2].join(1)
        threads[0].join(.6)
        child.stdout.close()
    return child.returncode


if __name__ == "__main__":
    args = sys.argv[1:]
    rules = None
    if args[:1] == ["--rules"] and len(args) >= 2:
        rules = load_rules(args[1])
        args = args[2:]
    if args[:1] != ["--"]:
        raise SystemExit("usage: thought_gateway.py [--rules FILE] -- ABSOLUTE_EXECUTABLE [args...]")
    raise SystemExit(relay(args[1:], rules))
