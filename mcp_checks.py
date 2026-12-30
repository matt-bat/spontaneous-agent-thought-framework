"""Run explicitly with requirements-mcp installed. No external provider required."""
import asyncio
import json
import os
import secrets
import sys
import tempfile
import threading
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP

from host_runtime import Runtime
from live_demo import fixture
from test_host import Alternate
from thought_service import Server

ROOT = Path(__file__).resolve().parent
sample = FastMCP("test downstream")


@sample.tool()
def example(value: int) -> dict[str, object]:
    """Return a structured test value."""
    if value < 0:
        raise ValueError("negative")
    return {"status": "busy", "number": value, "leaked": "THOUGHT_TOKEN" in os.environ}


async def session(args, env, check):
    params = StdioServerParameters(command=sys.executable, args=args, env=env)
    async with stdio_client(params) as pipes:
        async with ClientSession(*pipes) as client:
            await client.initialize()
            return await check(client)


async def companion(client):
    tools = (await client.list_tools()).tools
    assert {t.name for t in tools} == {"thought_list","thought_status","thought_request",
                                       "thought_cancel","thought_feedback"}
    result = await client.call_tool("thought_request", {"key":"it","focus":"cooldown"})
    assert not result.isError, result
    run = result.structuredContent["id"]
    for _ in range(1200):
        result = await client.call_tool("thought_status", {"run":run})
        if result.structuredContent["status"] not in ("queued","running"):
            break
        await asyncio.sleep(.05)
    assert result.structuredContent["status"] == "accepted", result
    item = result.structuredContent["proposal"]
    await client.call_tool("thought_feedback", {"proposal":item,"rating":"useful"})
    listed = await client.call_tool("thought_list", {})
    assert listed.structuredContent["items"][0]["rating"] == "useful"


async def downstream(client):
    tools = await client.list_tools()
    good = await client.call_tool("example", {"value":42})
    bad = await client.call_tool("example", {"value":-1})
    assert good.structuredContent == {"status":"busy","number":42,"leaked":False}
    assert bad.isError
    return tools, good, bad


async def checks():
    with tempfile.TemporaryDirectory() as tmp:
        options = {} if "--live" in sys.argv else {"factory": Alternate}
        runtime = Runtime(Path(tmp)/"test.db", fixture(), allow_atlas=True, **options)
        token = secrets.token_urlsafe(32)
        with Server(runtime, token, 0) as server:
            env = {"THOUGHT_TOKEN":token,"THOUGHT_PORT":str(server.server_port)}
            runtime.start()
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                await session([str(ROOT/"thought_mcp.py")],env,companion)
                print("Companion OK",flush=True)
                args = [str(ROOT/"mcp_checks.py"),"--fixture"]
                direct = await session(args,{},downstream)
                before = runtime.last
                gateway = [str(ROOT/"thought_gateway.py"),"--",sys.executable,*args]
                assert await session(gateway,env,downstream) == direct
                assert runtime.last > before
                print("Gateway parity and activity OK",flush=True)
                assert len(runtime.view().nodes) == 2
                config = Path(tmp)/"rules.json"
                config.write_text(json.dumps({"example":{"field":"status","related":"retries",
                    "values":{"busy":"The queue is busy."}}}))
                monitored = [gateway[0],"--rules",str(config),*gateway[1:]]
                assert await session(monitored,env,downstream) == direct
                for _ in range(30):
                    nodes = runtime.view().nodes
                    if len(nodes) == 3:
                        break
                    await asyncio.sleep(.05)
                assert len(nodes) == 3 and any(n.text == "The queue is busy." for n in nodes.values())
                from thought_sdk import Client
                atlas = Client(token,server.server_port).atlas()
                assert len(atlas["nodes"]) == 3 and not any(n["text"] for n in atlas["nodes"])
                print("Approved observation and private atlas OK",flush=True)
            finally:
                server.shutdown()
                runtime.close()
        assert await session(gateway,env,downstream) == direct
        print("Gateway outage OK")


if __name__ == "__main__":
    if "--fixture" in sys.argv:
        sample.run(transport="stdio")
    else:
        asyncio.run(asyncio.wait_for(checks(),120))


