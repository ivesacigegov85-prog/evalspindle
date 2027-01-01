# EvalSpindle · English guide

**Test your agents like software.** Give an agent a task, check the result and the actions it took, then replay the first failure. Keep the same test when you change the prompt, the tools or the model.

[Project home](README.md) · [简体中文](README.zh-CN.md) · [Documentation](docs/README.md) · [One-minute tour](docs/walkthrough.md) · [GitHub releases](https://github.com/ivesacigegov85-prog/evalspindle/releases)

**1.0.0rc3** · Python 3.11+ · MIT · 36 synthetic tasks · Local SQLite by default

![Two recorded outputs showing the precise point at which a candidate lost a previously passing task](docs/images/difference.png)

## Pick a starting point

| I want to… | Start here |
| --- | --- |
| Run my first test without a key | [Install and get a green control](#install-and-get-a-green-control) |
| See what a prompt change actually fixed | [Compare prompt versions](#compare-prompt-versions) |
| Find a failure that only happens sometimes | [Diagnose a flaky agent](#diagnose-a-flaky-agent) |
| Test my own application | [Connect a real agent](#connect-a-real-agent) |
| Show the evidence in a browser | [Open Studio](#open-studio) |
| Decide whether a change can ship | [Set a release policy](#set-a-release-policy) |

## Install and get a green control

Use a fresh virtual environment. On Windows, start with `py -3.12 -m venv .venv` and run `.\.venv\Scripts\Activate.ps1` in PowerShell. On Linux or macOS, use `python3 -m venv .venv` and `source .venv/bin/activate`.

```sh
git clone https://github.com/ivesacigegov85-prog/evalspindle.git
cd evalspindle
python -m pip install .
evalspindle run starter --min-success 1 -o artifacts/first
evalspindle verify artifacts/first
```

Expect **10/10** with the local reference implementation. Open `artifacts/first/report.html` to inspect the results or keep `report.json` as a baseline. The six formats also include CSV, Markdown, JUnit XML and a GitHub Actions summary. The control checks your installation. It measures a deterministic program designed for the fixtures.

For a packaged installation, download the wheel and `SHA256SUMS` from the [release page](https://github.com/ivesacigegov85-prog/evalspindle/releases). Check the hash before installing. The wheel includes Studio. Install it with the `web` extra to use the server. The examples below assume a source checkout.

## Compare prompt versions

```sh
evalspindle run -c examples/prompts.yaml -o artifacts/prompts
evalspindle analyze artifacts/prompts/report.json artifacts/prompts/report.json --base original --candidate normalized
```

The [plan](examples/prompts.yaml) repeats the same tag extraction task three times. **Original passes 0/3. Normalized passes 3/3.** Both use the same local fixture. The deliberate control has a zero minimum success threshold. In a real experiment, keep a meaningful minimum and include more than one task.

The comparison pairs task IDs and definition hashes. If you edit a task or its checks, the report calls it out separately. Read the [decision guide](docs/analysis.md) for changes in coverage, runtime, cost and uncertainty.

## Diagnose a flaky agent

```sh
python -m examples.repeats
evalspindle stability artifacts/repeats/report.json --enforce
```

The second command **exits 1 by design**. The counter drops its last batch on trial 2. Three trials pass and one fails. Compare the first pass with the first non-pass using the replay command printed by the example. The recorded data stays local.

| Observation | Interpretation |
| --- | --- |
| 3/4 pass, 75% agreement | Investigate the differing trial. |
| 0/4 pass, 100% agreement | The error is repeatable. A correctness gate should block it. |
| 4/4 pass, 50% agreement | Several answers may be valid. Check the task contract before requiring identical outcomes. |
| One observation | Agreement is unavailable. Add repeats before drawing conclusions. |

The [repeatability guide](docs/stability.md) shows how to check a single agent, export a trace-free summary and tune thresholds.

![Recorded local CPU experiment showing one mixed pair, five consistently passing pairs and links to the relevant repeats](docs/images/stability.png)

## Connect a real agent

A local application can use the Python SDK without starting a server. This example registers an adapter that receives the public task input. Its grader reads an independent expected value.

```python
from evalspindle import (
    AgentSpec, Engine, Plan, Registry, Reply, Store, Suite, Task, diagnose_stability,
)

async def invoice_agent(turn, agent, remaining):
    return Reply(output=sum(turn.input["line_items"]))

registry = Registry()
registry.adapter("invoice", invoice_agent, version="1")
task = Task(
    id="invoice-total",
    name="Invoice total",
    description="Return the sum of the line items in cents.",
    input={"line_items": [225, 90, 185]},
    expected=500,
)
plan = Plan(
    suite=Suite(name="Billing", tasks=[task]),
    agents=[AgentSpec(name="billing-v1", adapter="invoice")],
    repeats=3,
)
with Store(":memory:") as db:
    report = Engine(db, registry).run(plan)
    assert report.summary["passed"] == 3
    assert diagnose_stability(report).decision == "pass"
```

For a process boundary, try the [Python worker](examples/python.yaml) or [command adapter](examples/command.yaml). Use only trusted code. A separate process still inherits local operating-system permissions. The [adapter guide](docs/adapters.md) covers custom tools, plugins and HTTP models.

Built-in transports support OpenAI Responses, OpenAI Agents SDK, Anthropic Messages, Gemini, Ollama and compatible HTTP endpoints. Preview the plan with `evalspindle run -c examples/providers.yaml --quote`. This does not start inference. Review the pricing date, input scope and limits before approving any network plan. Never put credentials in task files. Unreported usage stays unknown and unresolved charges can keep funds reserved.

In a [recorded local CPU experiment](docs/local-models.md), Qwen2.5 0.5B passed 2/6 and SmolLM2 360M passed 0/6. Both produced repeatable outcomes. The result describes three tasks, two repeats and those exact settings. It is too small to rank model families.

## Open Studio

From the repository root with Docker Compose installed, run `docker compose up --build -d`. Visit [127.0.0.1:8765](http://127.0.0.1:8765). A fresh default volume runs the bundled offline demonstrations. Container storage is separate from the CLI database on your host.

![Studio with pass rates, runtime and cost from offline trials](docs/images/dashboard.png)

- In **Runs**, open a repeated run and inspect the task breakdown. Open a numbered trial to see observed actions and returned data.
- In **Compare**, select a baseline and candidate. Open a lost task and follow its first differing event. Replay reads stored evidence. **Run again** starts a new execution.
- In **Reports**, export the evidence. To inspect existing host archives, follow the [review workflow](docs/reports.md#explore-a-folder-of-exports-in-studio).

Studio supports English and Simplified Chinese, dark and light themes, SQLite and PostgreSQL. Keep the server on loopback. See [deployment](docs/deployment.md) for backup, source builds and the optional PostgreSQL service.

## Set a release policy

```sh
evalspindle run core --repeats 3 --min-success 0.9 -o artifacts/gate
evalspindle stability artifacts/gate/report.json --min-repeats 3 --max-flaky 0 --enforce
```

The first command checks task success. The second rejects any task with mixed verdicts or insufficient evidence. Add a pinned baseline to detect losses and budget growth. Read [CI integration](docs/ci.md) for required checks, threshold behavior and summaries.

**Evidence boundaries.** Deterministic assertions and optional model judgments are reported separately. Traces contain observable events only. The verifier checks internal consistency and the six rendered files. Verify the origin of shared archives independently. Read the [security policy](SECURITY.md), [pricing notes](docs/pricing.md) and [tested scope](docs/verification.md) before relying on a result.

## Extend EvalSpindle

[Write a task](docs/authoring.md) · [Build a scorer](docs/scorers.md) · [Python SDK](docs/sdk.md) · [CLI](docs/cli.md) · [HTTP API](docs/api.md) · [Contribute a benchmark](marketplace/README.md)

[Contributing](CONTRIBUTING.md) · [Good first issues](docs/good-first-issues.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
