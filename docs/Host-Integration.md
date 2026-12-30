# Connect a host to the thought layer

**Local preview · API 1.0 · Tested on Windows with Python 3.12, Node 24 and MCP Python SDK 1.30.0.**

The host chooses when to request an idea, how to show it, and whether to act. The service accepts approved observations, manages its queue, calls a trusted evaluator, and keeps advisory results in a local SQLite inbox. A companion can expose those operations as MCP tools. An optional gateway can signal activity from an existing MCP connection without changing the tools it carries.

~~~text
Python or Node host ── HTTP ──────┐
                                  │
Agent ── MCP companion ── HTTP ───┼─► local service ─► evaluator / SQLite
                                  │
Agent ── stdio gateway ── activity┘
              │
              └── stdio ──► existing MCP server
~~~

## 1. Start a private service

Use the repository root as the working directory. Only the companion and MCP integration check require the optional Python SDK. The [local evaluation guide](Local-Evaluation.md) covers Ollama and the two required models for the default evaluator. Start Ollama first. Keep cloud features disabled for strictly local processing.

~~~powershell
python -m venv .venv
$python = (Resolve-Path .venv/Scripts/python.exe).Path
& $python -m pip install -r requirements-mcp.txt
$env:THOUGHT_TOKEN = (& $python -c "import secrets; print(secrets.token_urlsafe(32))")
$env:THOUGHT_PORT = "8176"
& $python thought_service.py --demo --database ../thought-demo.sqlite3 --background
& $python -c "from thought_sdk import Client; print(Client().capabilities())"
~~~

Keep this shell open for the examples. Children must receive the same environment. Do not paste the token into configuration committed to Git. For a persistent deployment, provision the token through a local secret manager. The service accepts only loopback HTTP, exact numeric Host, no Origin and a bearer token. It is designed for a single trusted local account. Anyone holding that token can control the entire service. Do not expose this port through a tunnel or reverse proxy.

Omit `--background` for a terminal process, for diagnostics, or under a supervisor. No system service or login task is installed. The optional `--idle` flag enables the worker after 15 minutes without activity. The host should signal all user activity directly. An MCP gateway sees only tool calls. Without an activity source, the scheduler treats elapsed time as inactivity. To use your own graph replace `--demo` with `--snapshot PATH` pointing to a version-1 Memory snapshot. The graph loads once at startup. Use a private database per agent, graph and policy boundary. Never point the service and an independent worker at the same database.

Stop with the same environment. The command requires the service token.

~~~powershell
& $python thought_service.py --stop
~~~

For new propagation profiles see the [wave study](Wave-Study.md). The default remains legacy. The cross profile requires a static authorized graph and rejects observation writes.

## 2. Choose a client

The [OpenAPI 3.1 contract](openapi.json) describes the request and response shapes. Both SDKs use the same endpoint and environment. No model identifier appears in their public calls.

~~~python
from thought_sdk import Client

client = Client()
client.activity()
receipt = client.start("cooldown", key="demo-request-1")
result = client.wait(receipt["id"])
print(result)
if result["status"] == "accepted":
    proposal = next((p for p in client.thoughts() if p["id"] == result["proposal"]), None)
    if proposal:
        print(proposal["decision"]["candidate"])
~~~

~~~js
import { ThoughtClient } from "./thought_sdk.mjs";
const thoughts = new ThoughtClient();
console.log(await thoughts.capabilities());
const job = await thoughts.start("cooldown", "demo-request-1");
console.log(await thoughts.status(job.id));
console.log(await thoughts.thoughts());
~~~

The examples deliberately share a retry key. Reusing a key with changed focus returns 409. Generate a new key per independent request. The service keeps terminal jobs for at least 24 hours and prunes old receipts on submission. It limits waiting jobs to eight. A queued job expires after its configured time allowance. Queued and running jobs left by an earlier process become interrupted without automatic replay. Cancel via `client.cancel(id)`. The inbox insert and completion receipt share a transaction. If completion already won, cancellation returns the terminal receipt. A client timeout alone does not cancel work. Host polling should use backoff.

**Observation example.** Call `client.observe("obs-17", "Repeated retries can overload a queue.", "retries", "synthetic")`. Keep the returned id. The service adds one placement linked to an authorized base ID and stores the source label. It supports at most 128 additional observations. Only pass curated, purpose-approved text. `client.forget(id)` removes this observation and inbox entries citing it, invalidates current work and leaves base memories intact. It cannot retract copies already sent to clients, remove a snapshot entry, or securely erase backup media. Source and observation data are plaintext. Pause before changing permissions and use a fresh database for a different scope.

**Custom evaluator.** A trusted Python host can construct `Runtime(database, web, guard=guard, factory=MyEvaluator)`, call `runtime.start()`, and serve it through `Server(runtime, token, port)`. Always close the runtime after shutting the server down. The factory receives a Budget, previous proposal texts and keyword arguments sources, post and threshold. Implement `consider(request)` returning a validated Decision. See test_host.Alternate for a minimal deterministic implementation. A custom provider must reserve cost before each call, enforce its own data permissions, compare against source and proposal history, and honor cancellation. The bundled Ollama adapter implements those checks for its local profile. The factory is trusted Python code, never selected by HTTP request data.

## 3. Add the companion over stdio

Configure your host to launch the venv Python executable with an absolute path to thought_mcp.py. Pass THOUGHT_TOKEN and THOUGHT_PORT via the host's secret/environment mechanism. Some MCP clients filter inherited variables. No placeholder substitution is assumed here.

~~~json
{
  "mcpServers": {
    "thoughts": {
      "command": "C:/absolute/project/.venv/Scripts/python.exe",
      "args": ["C:/absolute/project/thought_mcp.py"]
    }
  }
}
~~~

Call thought_request with key and optional focus, poll thought_status with run, then read thought_list. Use thought_cancel for pending work and thought_feedback for explicit user ratings. There are no model-facing administration or ingestion tools. Treat results as untrusted advisory text. The companion exits with its stdio session. Idle work belongs to the independent service.

## 4. Optionally insert a gateway

For one existing stdio server, save its original entry. Set the command to the gateway's Python executable. Replace its arguments with the following list, preserving the actual downstream command and arguments after the separator.

~~~json
["C:/absolute/project/thought_gateway.py", "--", "C:/absolute/server/python.exe", "C:/absolute/server/main.py"]
~~~

The gateway is a transparent one-to-one transport relay. Initialization, negotiated version, progress, cancellation, structured results and errors pass between the original peers. There is no second capability negotiation, tool renaming or automatic retry. Use one process per route. Input must be newline-delimited MCP messages up to 4 MiB. Use an absolute executable, never a shell script. Standard output is protocol-only. The child receives a small platform environment allowlist. Servers that rely on other inherited secrets require independent configuration. Use only trusted servers. Environment filtering does not sandbox their filesystem privileges.

By default the gateway emits empty activity events on tools/call. Optional [capture rules](Atlas.md) map permitted structured outputs to fixed observations and configured tool labels. Events are best effort and bounded. If the service is unavailable, the gateway continues forwarding. To roll back restore the saved entry and reconnect. This preview has no remote HTTP gateway, credential brokerage or multi-server aggregation.

## 5. Verify

Run these checks from a clean checkout. Use the optional MCP environment for the second command. Only the last two commands invoke Ollama. service_checks.py starts an isolated service on an ephemeral port and requires Node 22+.

~~~sh
python -B -m unittest
python -B mcp_checks.py
python -B service_checks.py
python -B live_checks.py
~~~

The MCP test compares a direct server with the relayed server, checks structured success and tool errors, verifies token isolation and repeats the calls during a service outage. The live checks use synthetic examples. A different model version can produce an abstention.

Protocol references include the [official Python SDK](https://github.com/modelcontextprotocol/python-sdk), [lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle), [transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) and [tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
