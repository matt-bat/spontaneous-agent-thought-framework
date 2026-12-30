"""Launch the actual service and exercise its Node client against the local models."""
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from thought_sdk import Client

ROOT = Path(__file__).resolve().parent


def check():
    with tempfile.TemporaryDirectory() as directory:
        token = secrets.token_urlsafe(32)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = sock.getsockname()[1]
        env = dict(os.environ, THOUGHT_TOKEN=token, THOUGHT_PORT=str(port))
        db = str(Path(directory)/"state.sqlite3")
        server = subprocess.Popen([sys.executable, "thought_service.py", "--demo",
                                   "--database", db], env=env, cwd=ROOT)
        try:
            client = Client(token,port)
            for _ in range(100):
                try:
                    client.capabilities()
                    break
                except OSError:
                    if server.poll() is not None:
                        raise RuntimeError("service exited early")
                    time.sleep(.1)
            else:
                raise TimeoutError("service failed to start")
            subprocess.run(["node","sdk_checks.mjs"], cwd=ROOT, env=env, check=True, timeout=120)
            assert client.thoughts()[0]["rating"] == "useful"
            print("Python SDK confirmed Node feedback")
        finally:
            server.terminate()
            server.wait(timeout=5)


if __name__ == "__main__":
    check()
