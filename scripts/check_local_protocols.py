"""Check text request builders, response parsing and the Agents SDK against offline llama.cpp.

This optional standalone check accepts no URL, credential, model or input from the caller.
Only use it with your own offline server. The application never starts this script.
"""

import argparse
import asyncio
import json
import os
import sys
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from time import perf_counter

import httpx

from evalspindle import AgentSpec
from evalspindle.adapters.providers import extract, message, request_for, sdk
from evalspindle.core.models import TURN_PROTOCOL, Turn, digest

ADDRESS = ("127.0.0.1", 21436)
ROOT = f"http://{ADDRESS[0]}:{ADDRESS[1]}"
MODEL = "es-qwen-1.5b"
PATHS = {
    "openai": "/v1/responses",
    "anthropic": "/v1/messages",
    "openai-agents": "/v1/responses",
}
TURN = Turn(
    task_id="copy-rack",
    description="Copy the label in input exactly, preserving case.",
    input={"label": "indigo"},
    tools={},
    forbidden=[],
)
LIMIT = 96


def review() -> dict:
    packages = ("evalspindle", "openai", "openai-agents", "httpx", "httpx2")
    data = {
        "target": ROOT,
        "paths": PATHS,
        "model": MODEL,
        "turn_protocol": TURN_PROTOCOL,
        "prompt": message(TURN),
        "calls": len(PATHS),
        "max_output_tokens_each": LIMIT,
        "api_usd": 0,
        "source": "Operator-owned offline CPU only. No external proxy or metered relay.",
        "as_of": "2027-01-01",
        "client_versions": {pkg: version(pkg) for pkg in packages},
    }
    return {**data, "approval": digest(data)[:16]}


def local_only(event, args):
    if event == "socket.connect" and args[1] != ADDRESS:
        raise RuntimeError("Only the fixed loopback server can be used")
    if event == "socket.getaddrinfo" and args[0] != ADDRESS[0]:
        raise RuntimeError("Unexpected name lookup")


async def run_one(name, path, local, calls):
    spec = AgentSpec(name="local-test", adapter=name, model=MODEL)
    if name == "openai-agents":
        import httpx2
        from openai import AsyncOpenAI

        async def check_request(req):
            if str(req.url) != ROOT + path or req.method != "POST" or calls:
                raise RuntimeError("Unexpected SDK request")
            calls.append(req.url.path)

        http = httpx2.AsyncClient(
            trust_env=False, follow_redirects=False, event_hooks={"request": [check_request]}
        )
        async with AsyncOpenAI(
            api_key="loopback-placeholder",
            base_url=ROOT + "/v1",
            max_retries=0,
            http_client=http,
            timeout=100,
        ) as client:
            return await sdk(TURN, spec, LIMIT, "loopback-placeholder", client)

    # Preserve the exact body and path. Never send to the vendor origin.
    url, headers, payload = request_for(spec, message(TURN), LIMIT, "loopback-placeholder")
    if httpx.URL(url).path != path:
        raise RuntimeError("Unexpected request path")
    calls.append(path)
    response = await local.post(ROOT + path, json=payload, headers=headers)
    response.raise_for_status()
    return extract(name, response.json())


async def check() -> list[dict]:
    rows = []
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=100) as local:
        info = await local.get(ROOT + "/v1/models")
        info.raise_for_status()
        if [item["id"] for item in info.json()["data"]] != [MODEL]:
            raise RuntimeError("Unexpected local model")
        for name, path in PATHS.items():
            start = perf_counter()
            calls = []
            row = {"client": name, "calls": calls}
            try:
                async with asyncio.timeout(110):
                    reply = await run_one(name, path, local, calls)
                row.update(
                    usage=reply.usage.model_dump(),
                    output_type=type(reply.output).__name__,
                    requested_tools=[x.name for x in reply.calls],
                    expected_match=reply.output == TURN.input["label"] and not reply.calls,
                )
            except Exception as exc:
                row.update(error_type=type(exc).__name__, expected_match=False)
            row["elapsed_ms"] = round((perf_counter() - start) * 1000, 4)
            rows.append(row)
    return rows


async def guarded_check():
    # The Windows event loop needs its private socket pair before this process-wide check.
    sys.addaudithook(local_only)
    return await check()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--quote", action="store_true")
    choice.add_argument("--approve", metavar="REVIEWED_CODE")
    args = parser.parse_args()
    try:
        quote = review()
    except PackageNotFoundError:
        parser.error("Install the locked agents extra first")
    if args.quote:
        print(json.dumps(quote, indent=2))
        return 0
    if args.approve != quote["approval"]:
        parser.error("Review a current quote first")
    for key in tuple(os.environ):
        if key.startswith(("OPENAI_", "ANTHROPIC_")):
            del os.environ[key]
    os.environ["OPENAI_AGENTS_DISABLE_TRACING"] = "1"
    try:
        measured = datetime.now(UTC).isoformat()
        rows = asyncio.run(guarded_check())
    except Exception as exc:
        parser.error(f"Check the offline server and model alias ({type(exc).__name__})")
    print(json.dumps({"review": quote, "measured_utc": measured, "results": rows}, indent=2))
    return 0 if all(r["expected_match"] and len(r["calls"]) == 1 for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
