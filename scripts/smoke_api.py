"""Exercise an installed Studio using only the standard library and local synthetic input."""

import argparse
import json
import time
from urllib.request import ProxyHandler, Request, build_opener


def check(port: int, existing: str | None = None):
    client = build_opener(ProxyHandler({}))

    def fetch(path, body=None):
        request = Request(f"http://127.0.0.1:{port}" + path)
        if body is not None:
            request.add_header("Content-Type", "application/json")
            request.data = json.dumps(body).encode()
        with client.open(request, timeout=120) as response:
            return response.read()

    def api(path, body=None):
        return json.loads(fetch("/api/" + path, body))

    health = api("health")
    assert health["status"] == "ok" and health["allow_models"] is False
    assert b"EvalSpindle" in fetch("/") and b"assets/" in fetch("/")
    assert len(api("suites/core")["tasks"]) == 36
    if existing:
        identifier = existing
    else:
        suite = api("suites/meter-total")
        plan = {"suite": suite, "label": "HTTP smoke", "repeats": 2, "run_usd": 0, "daily_usd": 0}
        preview = api("quote", plan)
        assert not preview["requires_approval"] and preview["estimated_ceiling_usd"] == 0
        identifier = api("runs", {"plan": plan})["id"]
        end = time.monotonic() + 180
        while time.monotonic() < end:
            progress = api(f"runs/{identifier}/progress")
            if progress["status"] not in {"running", "queued"}:
                assert progress["status"] == "completed", progress
                break
            time.sleep(0.3)
        else:
            raise TimeoutError("Smoke run did not finish")
    report = api(f"runs/{identifier}")
    assert report["summary"]["passed"] == 2
    assert report["summary"]["tool_calls"] == 2
    assert report["summary"]["stability"] == 1
    assert report["summary"]["cost_usd"] == 0
    assert report["gates"]["reference"]["passed"]
    stability = api(f"runs/{identifier}/stability?agent=reference&min_agreement=1")
    assert stability["decision"] == "pass" and stability["always_passed"] == 1
    assert stability["groups"][0]["first_non_pass"] is None
    assert api(f"runs/{identifier}/stability?min_repeats=3")["decision"] == "review"
    trial = api(f"runs/{identifier}/trials/reference/meter-total/1")
    assert trial["output"] == 115 and any(e["kind"] == "tool_result" for e in trial["events"])
    assert trial == report["results"][0] and trial["dimensions"]["stability"] == 1
    for fmt in health["formats"]:
        data = fetch(f"/api/runs/{identifier}/reports/{fmt}")
        assert identifier.encode() in data, fmt
    return identifier


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--existing")
    args = parser.parse_args()
    print(check(args.port, args.existing))
