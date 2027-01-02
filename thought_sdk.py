"""Standard-library client for one local thought service."""
import http.client
import json
import os
import secrets
import re
import time


class ServiceError(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code
        super().__init__(f"{status} {code}")


def _id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{32}", value):
        raise ValueError("invalid ID")
    return value


class Client:
    def __init__(self, token=None, port=None, timeout=5):
        self.token = token or os.environ["THOUGHT_TOKEN"]
        self.port = int(port or os.environ.get("THOUGHT_PORT", "8176"))
        self.timeout = timeout

    def request(self, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        try:
            data = None if body is None else json.dumps(body, allow_nan=False).encode()
            conn.request("GET" if data is None else "POST", "/v1/" + path, data,
                         {"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
            res = conn.getresponse()
            value = json.loads(res.read(1048576))
            if res.status >= 400:
                raise ServiceError(res.status, value["error"])
            return value
        finally:
            conn.close()

    def capabilities(self):
        result = self.request("capabilities")
        if result["version"].split(".")[0] != "1":
            raise ServiceError(409, "incompatible_version")
        return result

    def start(self, focus=None, key=None):
        return self.request("runs", {"focus": focus, "key": key or secrets.token_hex(16)})

    def status(self, run):
        return self.request("runs/" + _id(run))

    def cancel(self, run):
        return self.request("runs/" + _id(run) + "/cancel", {})

    def wait(self, run, seconds=100):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            result = self.status(run)
            if result["status"] not in ("queued", "running"):
                return result
            time.sleep(.1)
        raise TimeoutError(run)

    def atlas(self):
        return self.request("atlas")

    def thoughts(self):
        return self.request("thoughts")["items"]

    def mechanisms(self):
        return self.request("mechanisms")["items"]

    def approve_mechanism(self,proposal,triggers,principle):
        return self.request("mechanisms/"+_id(proposal)+"/approve",
                            {"triggers":triggers,"principle":principle})

    def revoke_mechanism(self,proposal):
        return self.request("mechanisms/"+_id(proposal)+"/revoke",{})

    def feedback(self, proposal, rating):
        return self.request("thoughts/" + _id(proposal) + "/feedback", {"rating": rating})

    def activity(self):
        return self.request("activity", {})

    def observe(self, key, text, related, source):
        return self.request("observations", dict(key=key, text=text, related=related, source=source))

    def forget(self, observation):
        return self.request("forget", {"id": observation})

    def paused(self, value):
        return self.request("pause", {"paused": value})
