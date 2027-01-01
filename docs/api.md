# Local REST API

Start `evalspindle studio` with the web extra. The base URL is `http://127.0.0.1:8765/api`. Fetch `GET /api/openapi.json` for the version-matched schema. `from evalspindle.api.app import create_app` provides a FastAPI factory. No Swagger CDN or remote assets are needed.

The service targets one trusted workstation. It has no account authentication or multi-tenant isolation. Keep it bound to loopback. The server rejects cross-origin writes and unexpected hosts. Use a JSON body with `Content-Type: application/json` and an explicit content length for POST requests. The limit is 2,000,000 bytes. The API rejects executable plugins, command lines, new target URLs, custom credentials and user-provided rate cards. Cloud-capable presets require startup opt-in and a reviewed quote for each dispatch.

## Verify a local workflow

With a default local server running, use `python scripts/smoke_api.py` for a complete smoke check including six downloads. This standard-library example starts one run.

```python
import json
import time
from urllib.request import Request, urlopen

def call(route, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = Request("http://127.0.0.1:8765/api/" + route, data,
                      {"Content-Type": "application/json"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)

plan = {"suite": call("suites/meter-total"), "repeats": 2, "run_usd": 0}
assert not call("quote", plan)["requires_approval"]
run_id = call("runs", {"plan": plan})["id"]
while True:
    progress = call(f"runs/{run_id}/progress")
    if progress["status"] not in {"queued", "running"}:
        break
    time.sleep(0.25)
assert progress["status"] == "completed", progress
print(call(f"runs/{run_id}")["summary"]["success"])
```

## Routes relative to /api

| Method and path | Request and response |
| --- | --- |
| GET `/health` | Engine version, storage type, model opt-in, daily exposure and export names |
| GET `/agents` | Local profiles, saved revisions, model presets and integration names |
| POST `/agents` | Validated AgentSpec, e.g. `{"name":"small","model":"quick","revision":"1"}` |
| GET `/prompts` | Immutable versions with content hashes |
| POST `/prompts` | `{"name":"tone","version":"2","text":"Normalize case"}` |
| GET `/suites` | Built-in and local metadata |
| POST `/parse` | `{"text":"..."}` with a YAML or JSON task or suite, returns a normalized Suite |
| POST `/suites` | `{"id":"mine","version":"1","suite":...}` with a complete Suite |
| GET `/suites/{name}?version=1` | Suite object. Built-in task IDs also resolve |
| GET `/suites/{name}/download?fmt=yaml&version=1` | UTF-8 YAML or JSON attachment |
| POST `/quote` | Plan object, returns the priced configuration and signature without dispatch |
| POST `/runs` | `{"plan":...,"approval":null,"resume":null}` returns 202 with ID and cell count |
| GET `/runs?limit=100&offset=0` | Newest first, maximum page size 500 |
| GET `/runs/{id}/progress` | State, completed and total trials, error category |
| POST `/runs/{id}/pause` | Empty JSON object, 202 when the request is accepted |
| GET `/runs/{id}?lite=false` | Report. Lite mode excludes trial snapshots and events |
| GET `/runs/{id}/trials/{agent}/{task}/{trial}` | One recorded trial, one-based repeat number |
| GET `/runs/{id}/stability` | [Repeatability](stability.md) for a completed run. Optional `agent`, `min_repeats` (2–1000), `max_flaky` (0–50000), `min_agreement` (0–1). Returns 422 for an incomplete run or unknown agent. |
| GET `/runs/{id}/reports/{fmt}` | Attachment in html, markdown, json, csv, junit or github format |
| POST `/compare` | `{"before":"ID","after":"ID","base":"reference","candidate":"quick","gate":{"max_drop":0}}` |
| POST `/analysis?fmt=json` | Same selection, with an optional scenario. Returns a typed decision including coverage, losses, interval and projections. |
| POST `/analysis?fmt=markdown` | Same calculation as a downloadable UTF-8 decision brief. |

## Inspect a decision

For a completed matrix use its ID in both fields. The request below projects a hypothetical monthly workload for the local examples. Replace both placeholders with the same stored run ID.

```json
{
  "before": "RUN_ID",
  "after": "RUN_ID",
  "base": "reference",
  "candidate": "quick",
  "gate": {"min_success": 0.9, "max_drop": 0},
  "scenario": {"monthly_trials": 2500, "monthly_cap_usd": 0}
}
```

These endpoints read stored evidence. An HTTP 200 means the calculation succeeded. Check `decision` for `pass`, `review` or `block`. `/compare` returns the detailed list in `losses` and task IDs in `regressions`. The JSON `/analysis` response uses `regressions` for the detailed list. For a loss with a non-null `difference`, each present side supplies an event `seq` and `kind`. Read the corresponding trial using `baseline_trial` on the baseline and `trial` on the candidate. Match by event sequence in that trial. A missing side can indicate a shorter trace. No event payloads are embedded in the [decision](analysis.md).

## Execution policy

A network plan requires the user to inspect the price preview. Submit the reviewed value in `approval` only after consent. The fingerprint confirms configuration identity. It is not an authentication mechanism. Studio has one active job per process and allows at most 2,000 trials, 16 workers, USD 1 per model run and USD 2 per UTC day. Use the SDK or CLI for other trusted configurations.

After a pause, resubmit the same plan with `resume` set to the run ID. A run must be completed to compare. A short-lived `queued` state is possible before its first row exists. Check `progress` before loading the full report.

## Errors

A rejected body, unsuitable identifier or invalid definition returns 422. Missing objects return 404. A version conflict or busy job slot returns 409. Policy failures return 403. Missing or excessive content length returns 413. An unexpected content type returns 415. Treat structured field errors as guidance. No exception payload should be used as a credential or a model input.
