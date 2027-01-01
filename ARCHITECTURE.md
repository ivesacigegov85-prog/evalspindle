# Architecture

EvalSpindle runs a matrix of observable tasks against adapters. The evidence contract is shared by the SDK, command line and UI. The core has no dependency on a running API, commercial model, browser, container engine or separate database server.

```mermaid
flowchart TD
  Git["YAML / JSON / Python"] --> Models["Task • Suite • Plan"]
  Studio["React Studio"] --> API["FastAPI • one job coordinator"]
  API --> Models
  CLI["Typer CLI"] --> Models
  Models --> Quote["Validation and price review"]
  Quote --> Engine["Async run and worker lease"]
  Engine --> Trial["One trial per matrix cell"]
  Trial <-->|"Turn / Reply"| Adapter["Demo • subprocess • HTTP • trusted extension"]
  Trial --> Workspace["Disposable files and state"]
  Workspace --> Checks["Deterministic checks"]
  Checks --> Evidence["Observed events and objective result"]
  Trial -. "optional separate verdict" .-> Judge["Model judge"]
  Judge --> Evidence
  Engine --> Store[("SQLite or PostgreSQL")]
  Trial <-->|"holds and settlement"| Store
  Evidence --> Store
  Store --> Report["Comparison and quality gates"]
  Report --> Export["Six export formats"]
  Report --> API
```

## Module boundaries

| Package | Responsibility |
| --- | --- |
| [core](evalspindle/core) | Pydantic contracts, definition parser, portable schemas, pricing, redaction, virtual workspace, aggregates and report reconstruction |
| [adapters](evalspindle/adapters) | Stateless reference profiles, provider wire formats, optional SDK, trusted workers and an explicit extension registry |
| [runners](evalspindle/runners) | Async scheduling, retry and cancellation semantics, checkpoints, consent and per-trial event production |
| [evaluators](evalspindle/evaluators) | Objective assertions, bounded arithmetic and diagnostic dimension weights |
| [benchmarks](evalspindle/benchmarks) | Read-only synthetic task families loaded as independent copies |
| [storage](evalspindle/storage) | SQLAlchemy Core, database transactions, leases, immutable library versions and spend ledger |
| [reports](evalspindle/reports) | Read-only encoders, escaping and atomic file replacement |
| [cli](evalspindle/cli) | Plan resolution, flags, exit codes and optional service launch |
| [api](evalspindle/api) | Loopback HTTP surface, body limits, job lifecycle, catalog and frontend assets |
| [web](web/src) | React and TypeScript views, accessible SVG plots, form editor, bilingual labels and replay |

## State and ownership

A plan expands in agent, task and repeat order. Workers consume one iterator. A unique agent/task/repeat cell key prevents duplicates. Every completion stores the original ordinal, result and updated progress in one transaction. Reads restore enumeration order independently of completion timing. User-facing progress observes only committed trials.

The coordinator creates a run ID and random lease owner. Workers touch the lease during progress and a heartbeat runs at 12-second intervals. A fresh owner prevents another worker taking the same run for 45 seconds. An expired running record is displayed as paused. Only the current owner may write trial results or finish a run. A process can still die before its remote effect is known. Outstanding charge reservations prevent blind retries.

```mermaid
stateDiagram-v2
  [*] --> Queued
  Queued --> Running
  Running --> Paused: Stop requested or lease expired
  Paused --> Running: Same signature and safe checkpoint
  Running --> Completed: All trials stored
  Completed --> [*]
```

A completed run can fail its quality policy. A trial can pass, fail an assertion, encounter a runtime error, time out or be blocked by policy. A retry rebuilds the environment and preserves cumulative spend, token and call counters. A cooperative pause waits for in-flight trials. Resume skips every committed terminal outcome. Re-running is a new experiment.

## Evidence and accounting

- `runs` stores the sanitized manifest, time, signature, owner, counters and cached summary. External baseline comparisons are captured with the completed run.
- `cells` contains the ordered, typed trial result with recorded events and optional final snapshot.
- `reservations` represents held or settled nanodollar amounts by UTC date, run and cell. No database transaction spans network I/O.
- `library` stores immutable versions of suites, prompts and agent profiles. Saving identical content under an existing key is idempotent. A conflicting body requires a new version.

Paired comparisons require matching normalized task fingerprints. The run signature adds plan settings, price cards, engine and extension versions. Result stability includes observed output and final simulated state. Relative timings and usage may vary between executions. See [reports](docs/reports.md) and [pricing](docs/pricing.md).

## Deployment limits

The API has one worker thread for active runs and a bounded async pool per run. Use one Uvicorn process per workspace. The database coordinates writes across local clients. There is no distributed queue, remote executor, tenant boundary, authentication provider or automatic reconciliation of provider invoices. PostgreSQL is an alternate store. Use a separate workspace for each trust boundary.

The interface polls progress and loads lite result rows before fetching an individual trace. Initial history is paged, with more available from Runs. Benchmark data stays in Git. Extensions require explicit installation and activation. [Security](SECURITY.md) covers trust assumptions and [decisions](DECISIONS.md) records design rationale.
