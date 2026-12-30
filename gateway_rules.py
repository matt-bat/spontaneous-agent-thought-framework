"""Explicit mappings from successful structured MCP results to curated observations."""
import hashlib
import json
from pathlib import Path
import threading
import time

from memory import unique_fields


def parse(line):
    try:
        value = json.loads(line,object_pairs_hook=unique_fields)
        if isinstance(value,dict) and value.get("jsonrpc") == "2.0":
            return value
    except (ValueError,RecursionError):
        pass
    return {}


def load_rules(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"),object_pairs_hook=unique_fields)
    if type(data) is not dict or not 1 <= len(data) <= 64:
        raise ValueError("expected 1-64 named tool rules")
    def valid(s, size):
        return type(s) is str and bool(s.strip()) and len(s.encode()) <= size
    for name, rule in data.items():
        if (not valid(name,128) or type(rule) is not dict or set(rule) != {"field","related","values"}
                or not valid(rule["field"],128) or not valid(rule["related"],128)
                or type(rule["values"]) is not dict or not 1 <= len(rule["values"]) <= 32
                or not all(valid(k,128) and valid(v,1024) for k,v in rule["values"].items())):
            raise ValueError("invalid gateway rule")
    return data


def valid_id(value):
    return type(value) is int or (type(value) is str and 0 < len(value) <= 256)


class Tracker:
    def __init__(self,rules,clock=time.monotonic):
        self.rules, self.clock = rules, clock
        self.pending = {}
        self.lock = threading.Lock()

    def request(self,line):
        msg = parse(line)
        method, rid = msg.get("method"), msg.get("id")
        params = msg.get("params")
        if type(params) is not dict:
            params = {}
        with self.lock:
            if method == "notifications/cancelled":
                cancelled = params.get("requestId")
                if valid_id(cancelled):
                    self.pending.pop(cancelled,None)
                return False
            if not valid_id(rid) or type(method) is not str:
                return False
            if rid in self.pending:
                self.pending.pop(rid)
                return False
            if method != "tools/call":
                return False
            name = params.get("name")
            if type(name) is str and name in self.rules:
                now = self.clock()
                if len(self.pending) >= 256:
                    self.pending = {k:v for k,v in self.pending.items() if v[1] > now}
                if len(self.pending) < 256:
                    self.pending[rid] = (name,now+120)
            return True

    def response(self,line):
        msg = parse(line)
        rid = msg.get("id")
        if not valid_id(rid) or "method" in msg:
            return None
        with self.lock:
            entry = self.pending.pop(rid,None)
        if not entry or self.clock() >= entry[1] or "error" in msg:
            return None
        result = msg.get("result")
        if type(result) is not dict or result.get("isError",False) is not False:
            return None
        name = entry[0]
        rule = self.rules[name]
        data = result.get("structuredContent")
        if type(data) is not dict:
            return None
        value = data.get(rule["field"])
        if type(value) is not str or value not in rule["values"]:
            return None
        # All text comes from the operator's static rule. No argument or output substitution.
        text = rule["values"][value]
        digest = hashlib.sha256(json.dumps([name,rule["related"],text]).encode()).hexdigest()
        return {"key":"mcp-"+digest,"text":text,"source":name,"related":rule["related"]}
