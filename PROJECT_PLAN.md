# EvalSpindle project plan

**Mission** — Test your agents like software. A developer should be able to reproduce a failure, identify what changed, and understand the evidence and spend before shipping.

| Milestone | Work | Evidence required |
| --- | --- | --- |
| Discovery | Audit names, primary docs, source licenses and activity. Choose a defensible scope. | COMPETITOR_ANALYSIS.md and design decisions |
| 0.1 | Package, typed test format, local runner, deterministic assertions, ten cases, CLI. | Run in a fresh environment with no key. Verify negative controls. |
| 0.2 | Provider contracts, storage, budget reservations, API, web, reports. | Exercise transport contracts without billing, check export round trips and UI flows. |
| 0.3 | Replay, comparisons, prompt revisions, quality gates, GitHub Actions. | Inspect a known failure and show both blocking and passing CI paths. |
| 1.0 readiness | 30+ cases, extension catalog, localization, packaging, deployment, documentation and load tests. | Record actual measurements, compatibility checks and remaining release gates. |
| Handoff | Audit staged content and ship to the requested GitHub destination. | Verify the remote revision. Public release, account authorization and any spend require explicit approval. |

Work is tracked by capability, not by a claim of prior releases. See [tasks](TASKS.md), [progress](PROGRESS.md) and [decisions](DECISIONS.md). A separate core distribution path must work without Node, a database service or a provider account. No live paid tests, public releases, external messages or account changes by default.

For the candidate, review [measured verification](docs/verification.md), [local model evidence](docs/local-models.md) and [remaining release gates](ROADMAP.md).

## Public preview

1. Freeze a [review rubric](docs/readiness.md) before changing the candidate. Keep a copy of the preceding exports for compatibility tests.
2. Reduce time to the first meaningful failure with an editable project, local health checks and an offline evidence workflow.
3. Make comparisons actionable. Show comparable coverage, repeat counts, uncertainty and the impact of a team's workload. Keep historical exports readable.
4. Exercise the first run and the comparison loop in both languages. Document measured examples, an adoption pilot and the boundaries of the evidence.
5. Verify Windows and Linux builds, database upgrades, browsers, artifacts and publication hygiene. Publish only a reviewed source snapshot. No stable tag, package upload, managed compute or paid inference is part of this preview.

## RC3 • Investigate repeated failures

1. Give users an executable English walkthrough and connect it to both language entry points.
2. Diagnose mixed verdicts by agent and task, show the repeats that explain them and offer the same check in the SDK, CLI, HTTP API and Studio.
3. Correct settlement, transition and comparison edge cases. Keep prior verified evidence readable.
4. Rehearse a local upgrade on both platforms, then check source privacy and reproducible packages. Keep this a release candidate.
