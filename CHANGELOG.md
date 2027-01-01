# Changelog

## 1.0.0rc3 · Repeatability and evidence review

- Find mixed results, persistent failures and varying outputs with [repeatability checks](docs/stability.md). Use the same policy from the SDK, CLI or local HTTP API. Studio opens the exact pass or non-pass.
- Inspect a task from the heatmap and follow the slowest trial in a latency bucket. Link directly to a recorded event. Invalid event links now report the problem.
- Compare passing rates and costs without rounding a tie into a win. Include unsettled reservations on added tasks and identify effective price changes in the decision brief.
- Retain known usage on invalid provider responses. Enforce known token subtotals, guard resume transitions inside the lease transaction and check the optional Agents SDK before reserving funds.
- Reconcile archived trial events, checks, clocks, usage and summary before review. Preserve the original comparison arithmetic for RC1 and RC2 exports. Current decisions use the updated comparison rules.
- Follow the [English guide](README.en.md) or the [Chinese guide](README.zh-CN.md). The package includes a four-trial demonstration and a verified example of a mixed outcome in an earlier local model run.
- Stable three-part version tags retain the automatic draft workflow. Candidates use the local [release checklist](docs/release.md).
- Keep locally generated Markdown reports out of source distributions. The checkout release check rejects unexpected untracked source files.

## 1.0.0rc2 · Source preview

- Create a small editable project with `evalspindle init`, check the installation with `doctor` and find a deliberate failure from an empty Studio.
- Check exports with `verify` and inspect them in a temporary workspace with `review`. Both commands ship in the Python package.
- Compare task coverage, output agreement, success changes, task-mix sensitivity and projected monthly API spend in the [decision brief](docs/analysis.md). The SDK, CLI, REST service and bilingual Studio use the same calculation.
- Jump from an observed regression to the first different public event on either side. The downloadable brief includes pointers and omits conversation content.
- Strengthen credential filtering and definition checks. Make long trace panels reachable from the keyboard. Add first-use and accessibility checks in three browser engines.
- Add a [one-minute tour](docs/walkthrough.md), a [team pilot](docs/pilot.md) and [preview acceptance criteria](docs/readiness.md). No stable release or package publication is implied.

## 1.0.0rc1 · Development baseline

Initial release candidate. The earlier milestone numbers in the [roadmap](ROADMAP.md) describe development stages.

### Evaluation

- Introduced versioned YAML, JSON and Python plans, a deterministic local walkthrough, a ten-task starter and 36 original synthetic tasks across twelve categories.
- Implemented isolated simulated workspaces, typed checks, public event capture, optional model judgments, repeated and concurrent runs, retries, timeouts, pause, resume and local scheduling.
- Added OpenAI Responses and Agents SDK, Anthropic, Gemini, Ollama, compatible chat, Python, CLI and plugin adapters. Added preflight review, budget holds and explicit unknown measurements.

### Analysis and delivery

- Added paired regression detection, prompt revisions, configurable CI exit policies, immutable run evidence and replay. Export HTML, JSON, Markdown, CSV, JUnit XML and GitHub summaries.
- Added a bilingual React Studio, a local FastAPI service, SQLite and PostgreSQL stores, Docker Compose definitions and a repository-backed contribution catalog.
- Added locked build inputs, cross-platform verification jobs, draft release automation, an editor schema set and [developer guides](docs/README.md).

### Candidate notes

- Made database startup resilient to simultaneous SQLite journal initialization and rechecked concurrent budget claims.
- Added an offline [report checker](docs/reports.md) for six-file exports, recorded gates and baseline identity. Added a [Chinese PowerShell walkthrough](docs/quickstart.zh-CN.md) and database recovery checks.
- Added a [temporary review workspace](scripts/review_reports.py) to inspect complete exports interactively, preserving recorded exposure and disabling provider dispatch.
- Added a [bilingual report library](marketplace/templates/gallery.py) to the community catalog. It links several trusted exports in a browser without a running server.
- Stabilized floating-point totals and weighted scores across Python versions while retaining integer precision for counters.
- Aligned single-trial replay with the saved report, including repeat agreement and custom weights. The trace inspector now separates objective assertion counts from the seven diagnostic measurements.
- Removed exhausted tools from subsequent turns. The runner logs remaining allowances and versions the turn protocol in approvals, comparisons and checkpoint identities. Added a [local llama.cpp experiment](docs/local-models.md#two-turn-tool-use-with-llamacpp) with measurements from both behaviors. The [local protocol check](scripts/check_local_protocols.py) uses a fixed offline server and records parsing and SDK outcomes separately.
- Deferred the asynchronous event loop import until a trusted Python worker returns a coroutine, reducing startup work for synchronous agents.
- Review [verification results](docs/verification.md) and [operating boundaries](SECURITY.md) before deployment. The service is intended for a trusted local user. Paid-provider results and model quality rankings are outside the release evidence.
