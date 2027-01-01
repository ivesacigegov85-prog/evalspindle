# EvalSpindle

**Test your agents like software.** Run an agent against a disposable workspace, inspect what it changed, and catch regressions before merging.

[English guide](README.en.md) · [简体中文](README.zh-CN.md) · [Quickstart](docs/quickstart.md) · [Documentation](docs/README.md) · [Verification](docs/verification.md) · [Benchmark catalog](marketplace/README.md)

**1.0.0rc3 release candidate** · Python 3.11+ · MIT · Local by default · [Downloads](https://github.com/ivesacigegov85-prog/evalspindle/releases)

[Watch the one-minute walkthrough](docs/walkthrough.md) · [Read a decision brief](docs/analysis.md) · [Plan a team pilot](docs/pilot.md)

![EvalSpindle dashboard with measurements from the offline walkthrough](docs/images/dashboard.png)

## Find a regression in three commands

Start with Python 3.11 or newer and an active virtual environment. Get the source once.

```sh
git clone https://github.com/ivesacigegov85-prog/evalspindle.git
cd evalspindle
```

Run the next three commands individually.

```sh
python -m pip install .
evalspindle run extraction --quiet -o artifacts/base
evalspindle run extraction -a quick --baseline artifacts/base/report.json --max-drop 0 -o artifacts/candidate
```

The last command **should exit 1**. Quick keeps duplicate case variants of issue tags. Open `artifacts/candidate/report.html` to inspect the failed check. In the same shell run `evalspindle run starter --min-success 1` for a green control. No API key, provider SDK, UI or database service is required.

## Fix your own agent

```sh
evalspindle doctor
evalspindle init agent-check
cd agent-check
evalspindle run -c plan.yaml -o artifacts/before
```

The first run passes two out of three tests and exits 1. In `alert_agent.py`, replace `>` with `>=`. Change the revision in `plan.yaml` to `'2'`. Keep the expected results fixed.

```sh
evalspindle run -c plan.yaml --baseline artifacts/before/report.json -o artifacts/after
evalspindle verify artifacts/after --baseline artifacts/before/report.json
evalspindle analyze artifacts/before/report.json artifacts/after/report.json
cd ..
```

You should see **3/3 passed** and a gain of **33.33 percentage points**. With three tasks, the brief omits a sampling interval. This Python agent supplies no billing data, so its cost stays unavailable.

## Catch intermittent failures

```sh
python -m examples.repeats
evalspindle stability artifacts/repeats/report.json --enforce
```

One of four runs drops the last batch. The gate exits 1 and points to **trial 2**. Replay that trial to see the failure. An agent that always fails can still be perfectly repeatable, so keep a separate success threshold. See the [repeatability guide](docs/stability.md) for policies and a recorded CPU experiment.

## Open Studio

```sh
docker compose up --build -d
```

Open [localhost:8765](http://127.0.0.1:8765) after startup. The empty workspace executes ten local runs. The dashboard reads their actual measurements. `docker compose down` stops the service and preserves the named volume. For a source build, Windows instructions and PostgreSQL, see [deployment](docs/deployment.md).

**Try this experiment.** Start Core 36 with Reference, then Quick, and two repeats. This yields 144 trials. Compare the agents, filter to regressions and select the tag extraction trace. Open **First difference** to see the two observed actions side by side. Select either event to inspect the corresponding trace. Replay performs no model calls. **Run again** starts a new execution.

![Observable event timeline and failed assertion](docs/images/traces.png)

![A successful baseline output and the first failing candidate output side by side](docs/images/difference.png)

Already have complete exports? [Open them together in a temporary workspace](docs/reports.md#explore-a-folder-of-exports-in-studio) to compare runs and replay events without enabling inference.

## Decisions the evidence supports

| Question | Evidence |
| --- | --- |
| Did the agent do the work? | Compare structured answers, file content, state changes, tool arguments and unit cases against independent expectations. |
| Did my new prompt help? | Pair unchanged tasks by ID and definition hash. Compare pass rate, time and cost. List excluded changes separately. |
| Where did it fail? | Open the first failed repeat, including visible responses, tool results, file mutations, usage and errors. |
| Can I afford the change? | Review dated rate cards, preflight estimates, holds and measured usage. Check measured cost per trial and [project monthly spend](docs/analysis.md#project-spend-without-calling-a-provider) on matched tasks. |
| Can I release? | Set per-agent success, per-task drop and cost/time growth policies. Export JUnit XML and a GitHub Actions summary. |

The suite contains **36 original synthetic tasks** across summarization, extraction, file organization, table processing, arithmetic, planning, tools, JSON, calendars, orders, code and repair. Built-in code tasks use a bounded numeric language. The reference, quick and legacy programs provide controlled examples. Their scores have no bearing on real model rankings.

## Use the Python package

```python
from evalspindle import AgentSpec, Engine, Plan, Store, builtin

with Store(":memory:") as store:
    plan = Plan(
        suite=builtin("tools"),
        agents=[AgentSpec.local("reference"), AgentSpec.local("quick")],
        repeats=3,
    )
    report = Engine(store).run(plan)
    print(report.summary["agents"])
    print(report.gates)
```

Read the [SDK](docs/sdk.md), [CLI](docs/cli.md), [API](docs/api.md) and [task format](docs/authoring.md). Reports are available as standalone HTML, Markdown, JSON, CSV, JUnit XML and GitHub Actions Markdown. The [report guide](docs/reports.md) explains which evidence survives a round trip.

## Connect an agent

| Path | First step |
| --- | --- |
| Trusted Python callable | `evalspindle run -c examples/python.yaml` |
| Trusted JSON subprocess | `evalspindle run -c examples/command.yaml` |
| Prompt variants | `evalspindle run -c examples/prompts.yaml` |
| Ollama and local OpenAI-compatible HTTP | `evalspindle run -c examples/ollama.yaml --quote` |
| OpenAI Responses, OpenAI Agents SDK, Anthropic Messages and Gemini | `evalspindle run -c examples/providers.yaml --quote` |
| Two real models on a local CPU | [Repeat the model experiment](docs/local-models.md) |
| Tool behavior across three prompt revisions | [Inspect a before-and-after experiment](docs/local-models.md#two-turn-tool-use-with-llamacpp) |
| Custom adapter, tool or grader | [Install the example extension](marketplace/README.md) |

Every built-in HTTP transport requires a reviewed plan, including loopback. A missing metric stays unavailable. Costs are estimates using dated standard text rates. Unknown charges can leave budget reserved. Keep keys in the environment, review [pricing](docs/pricing.md) and read the [trust boundaries](SECURITY.md) before connecting a provider. Custom processes and extensions run as trusted code. Studio is a single-user local application.

## Build with us

Read the [architecture](ARCHITECTURE.md), [research](COMPETITOR_ANALYSIS.md), [roadmap](ROADMAP.md), [contributor guide](CONTRIBUTING.md) and [starter issues](docs/good-first-issues.md). See [actual verification and open release gates](docs/verification.md) before treating the candidate as stable.

[MIT license](LICENSE) · [Browser asset notices](web/public/NOTICE.txt) · [Code of conduct](CODE_OF_CONDUCT.md) · [Security reporting](SECURITY.md)
