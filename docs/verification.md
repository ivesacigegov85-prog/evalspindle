# Verifying EvalSpindle 1.0.0rc2

**Source preview · 2027-01-01 UTC** · [Acceptance criteria](readiness.md) · [Previous candidate](verification-rc1.md) · [Stable release gates](../ROADMAP.md#before-a-stable-tag)

These are local observations on Windows x86-64 and an emulated Linux x86-64 guest. Each row is a separate invocation. Do not add overlapping test runs together. Hosted CI and commercial inference were excluded. An intentionally bad agent can fail its quality gate while the test of that gate succeeds.

## Engine and storage

| Platform | Python | Database | Result |
| --- | --- | --- | --- |
| Windows | 3.12.14 | SQLite and disposable PostgreSQL 18.7 | 216 passed, 0 skipped, 83.47 s with coverage |
| Linux under QEMU | 3.12.16 | SQLite and disposable PostgreSQL 18.7 | 216 passed, 0 skipped, 898.54 s reported by Pytest |
| Windows | 3.11.18 | SQLite | 215 passed, the PostgreSQL case skipped |
| Windows | 3.13.18 | SQLite | 215 passed, the PostgreSQL case skipped |
| Windows | 3.14.11 | SQLite | 215 passed, the PostgreSQL case skipped |
| Windows | 3.15.3 | SQLite | 215 passed, the PostgreSQL case skipped |

Run these from a trusted checkout after [contributor setup](../CONTRIBUTING.md). To include the PostgreSQL case, set `EVALSPINDLE_TEST_POSTGRES_URL` to a **disposable** database before running Pytest.

```sh
uv run --no-sync python -m pytest -q --cov=evalspindle --cov-branch --cov-report=term-missing
uv run --no-sync python -m coverage report --include="evalspindle/core/*" --fail-under=85
uv run --no-sync python scripts/check_controls.py
uv run --no-sync python scripts/check_concurrency.py
uv run --no-sync python scripts/check_recovery.py
```

- Windows coverage combines executed statements and branches. The package covered 2,912 of 2,994 statements and 977 of 1,032 branches, **96.60%** combined. Core alone covered 934 of 942 statements and 309 of 318 branches, **98.65%** combined. Both thresholds are 85%. The core command exited 2 on the same data at a deliberately unattainable 100% threshold.
- The Linux test image supplied interpreter and locked dependencies. The revised source and tests were mounted read-only and selected ahead of the installed package. A pre-fix run was interrupted to include the managed SDK client correction. Only the complete post-fix run appears in the table. The separate runtime image has no test dependencies.
- The [control check](../scripts/check_controls.py) accepted 36 reference answers across 12 families and rejected 36 non-answers. It rejected another 36 near misses by equality or a numeric unit case, with all applicable schema, tool and state checks still passing. All 12 tool tasks rejected the correct visible answer when submitted without actions. The three bundled programs passed 36, 31 and 23 tasks respectively. The controls exercise selected mistakes and cannot rule out all false positives.
- Four independent processes contested 128 budget reservations on each database. Both admitted exactly 23, denied 105 and settled every hold. The PostgreSQL run used the same worker and a dedicated local harness. No money moved. The [worker recovery test](../scripts/check_recovery.py) lost its process at 17 checkpoints, waited for the actual 45-second lease and recovered all 216 trials with 180 passes. All replays, six files and the failing gate matched.
- The [SQLite backup example](deployment.md#verify-an-sqlite-backup) restored the complete 36-, 72- and 36-trial reports, checked integrity and refused to overwrite an existing backup.

## Installation and developer workflows

The build used Python 3.12.14, uv 0.14.0, Node 24.22.3 and pnpm 11.25.0. See [build and smoke commands](release.md).

- Installed the wheel and source archive separately in fresh environments without FastAPI, Uvicorn, OpenAI, Agents SDK or PostgreSQL packages. Both console scripts ran Core 36 with zero provider keys, returned 0 and 1 for the controls, wrote all six formats and appended GitHub job summaries to local files.
- The [installed CLI check](../scripts/smoke_install.py) exercised diagnostics, refusal to overwrite a project, an editable Python agent and the change from 2/3 to 3/3. It verified the six files, opened two reports in memory and enforced a blocking and a passing decision. Independent command and Python examples in a Windows path containing Chinese text and spaces both returned 42 with unmeasured costs.
- Added the web extra to a clean wheel environment. Diagnostics reported Studio available without provider extras. The service exposed 16 OpenAPI paths. The [HTTP example](api.md) returned 1.0. The [smoke client](../scripts/smoke_api.py) completed two tool trials, checked replay and downloads, then read the same ID after restart.
- Executed the six commands in the [team pilot](pilot.md). Exit codes were 0, 0, 1, 0, 0 and 1. The collection held 216 trials. The two decisions were PASS and BLOCK. The [cost gate test](../tests/test_reports_cli.py) covers the warning path with synthetic usage. Rerunning a test does not grant permission to incur charges.
- The catalog checker validated nine entries. Installed the repository's own [fruit plugin](../marketplace/README.md) in the development environment. Its adapter, tool and scorer passed both trials. The triage script, HTML gallery and six-file checker read the result. No third-party plugin was installed for the check.

## Real local inference and provider boundaries

[Four local jobs](evidence/rc2-local.json) add 38 trials. Ollama 0.40.26 scored 2/12 across two small models. One of two optional judge decisions was unavailable. The objective failure remained. Two llama.cpp tool runs scored 11/12 and 12/12. The [first-difference case](local-models.md#one-extra-field-changed-the-result) and [decision](evidence/rc2-contrast.md) retain that discrepancy. All API fees in these examples were USD 0. Local compute was required.

The [three-client check](evidence/rc2-loopback.json) used the same CPU model behind Responses, Messages and a loopback-injected OpenAI Agents SDK client. Each returned the expected value. [Provider fixtures](../tests/test_providers.py) cover official protocol shapes, the SDK-created client, redirect refusal, missing usage, declined spend and malformed replies with synthetic data. These checks do not validate vendor credentials, current quotas, hosted model quality or actual invoices. The [price sheet](pricing.md) records dated sources and limitations.

## Browser and archived evidence

```sh
pnpm --dir web check
pnpm --dir web build
uv run --no-sync pnpm --dir web exec playwright test --browser=chromium
uv run --no-sync pnpm --dir web exec playwright test --browser=webkit
uv run --no-sync pnpm --dir web exec playwright test --browser=firefox
```

Each engine passed all ten [Playwright tests](../web/tests) on Windows. The tests include a genuinely empty server, live runs, authoring, imports, sorting and filtering, prompt versions, pause and resume, failed-event links, keyboard replay, downloads and responsive layouts. Automated axe checks covered all ten screens in the two theme and language combinations. A scrollable trace panel exposed by the first audit now accepts keyboard focus and Page Down. Automated checks cannot certify full accessibility or native mobile compatibility.

The [one-minute tour](walkthrough.md) comes from a real 144-trial matrix on an empty local server. The recording harness rejected external requests. Only one run was created. Its [download](evidence/walkthrough.md) reports 36 paired tasks, five losses and a 13.89 percentage point decline.

For a separate compatibility check the review service opened ten RC1 sets and then four RC2 sets in separate temporary workspaces. The original reports, all 240 trial responses and all 84 exports matched the input. Three browser engines opened cross-run comparisons and replayed events on both sides in each collection. A model submission returned HTTP 403. All input checksums remained unchanged. The [review guide](reports.md#explore-a-folder-of-exports-in-studio) explains how to repeat the process with trusted files.

## Sustained workload

The installed Windows wheel ran three deterministic agents on all 36 tasks with SQLite on a shared machine. [The profiler](../scripts/profile_local.py) checks per-agent expected counts, zero errors and retries, agreement, database reload and exact JSON re-encoding.

| Repeats × concurrency | Trials | Expected passes | Wall time | Trial p95 | Reload |
| --- | --- | --- | --- | --- | --- |
| [10 × 8](evidence/rc2-profile.json) | 1,080 | 900 | 12.8412 s | 98.80 ms | 0.5874 s |
| [25 × 16](evidence/rc2-load.json) | 2,700 | 2,250 | 29.3699 s | 181.80 ms | 1.6416 s |

Both runs had 100% repeated outcome agreement. Identical wrong answers can agree. These measurements include contention from unrelated local checks. They cannot predict provider latency or capacity on another host.

```sh
python scripts/profile_local.py --repeats 10 --concurrency 8
python scripts/profile_local.py --repeats 25 --concurrency 16
```

## Deployment and distribution

See the [deployment instructions](deployment.md) and [release checklist](release.md). The Docker guest runs Alpine 3.25.1, Docker Engine 29.10.2 and Compose 5.8.1 under QEMU. Timings under emulation are unsuitable for capacity planning.

- Started RC1 separately with SQLite and PostgreSQL 18.7 and saved a two-trial tool run in each. Stopped both services, rebuilt the runtime with RC2 and recreated Studio on each original volume with demo seeding off. Both health responses named RC2, the intended backend and disabled model calls. Each deployment read the earlier run, created a second one and read it again by ID. Each [HTTP check](../scripts/smoke_api.py) verified the tool result, counters, stability, gate and all six downloads. Both containers were healthy on the same image, with a read-only root and UID/GID 10001.
- On a separate empty Compose volume the default first start executed ten runs and 257 trials. In the 144-trial matrix, 134 passed. Stopped the service and removed the container with `docker compose down`, then started a new container on that volume. The second run list was byte-for-byte identical. No new demo rows appeared.
- With writers stopped, restored a [custom PostgreSQL backup](deployment.md#rehearse-postgresql-recovery) into an empty database. The original and restored databases each had two runs and four trials. Sorting and comparing the complete rows of `runs`, `cells`, `reservations` and `library` found no differences. Separately copied the SQLite files from a read-only volume, backed up the copy using the SQLite API and checked integrity. Across both databases, the restored reports, 24 rendered files and eight individual replays matched the originals. This small upgrade check does not simulate arbitrary database corruption or a production-scale migration.
- Built twice from the same clean export using frozen dependencies and the same toolchain. Both SHA-256 entries matched across builds. The wheel digest was `a11080c38524907e78869fb17629aab512b225859060d5990bf14b75297ea12a`. Rebuild the frontend before comparing an installed wheel. The source distribution includes this document, so its final digest belongs in the external checksum file.

In a separate container with networking disabled, the installed runtime passed all 36 reference cases. The Python and command adapters each returned 42. All **70 files** under the installed package, including the frontend assets and typing marker, matched the Windows wheel byte for byte, excluding bytecode. The [release checklist](release.md#compare-a-bundled-wheel-with-the-runtime-image) includes the comparison code.

The Linux runtime also verified the ten earlier and four current archived runs, the original report gallery and the current [decision](evidence/rc2-contrast.md). It reproduced the Windows control counts for correct references, non-answers, near misses and omitted tools. The local archive holds the complete synthetic recordings. The public source includes summaries and selected illustrations.

## Contributor and source checks

From a clean checkout, use the [contributor commands](../CONTRIBUTING.md) and the [release procedure](release.md), then check the workflow files and the proposed source history.

```sh
uv lock --check
uv run --no-sync python scripts/check_docs.py --exercise
actionlint
git diff --check
git fsck --strict --full
git rev-list --all --parents
git rev-parse "HEAD^{tree}"
gitleaks git --redact=100 --log-opts="--all" .
gitleaks dir --redact=100 .
```

Run the last two checks in a dedicated source-only checkout. Exclude local environments and recordings from publication. Check both author and committer against the intended public identity locally. Never paste raw private commit logs into an issue. Record the expected tree ID outside the tree. Compare it with a separate checkout of the submitted revision. A ZIP of a checkout alone cannot prove which parent commits are reachable.

- The frozen lock, Ruff lint and formatting, platform type checks, TypeScript, Prettier, generated schemas, catalog and workflow syntax checks passed. The documentation check parses Python snippets, runs selected examples and checks relative destinations including Markdown heading links. Separate fixtures rejected five bad links and accepted duplicate headings and a percent-encoded Chinese target.
- To test the control script itself, a disposable process returned the unchanged answer for `tag-scan` instead of a near miss. A separate check made the tool sequence optional for `meter-total`. Both raised the intended error with the affected task ID. No definition on disk changed.
- A local rehearsal exported the source without Git metadata and produced one new parentless commit. The tree IDs and all 225 files matched. Both identity fields used a GitHub no-reply address. No previous commit object was present. Gitleaks 8.30.1 found no matches in the new history or checkout. A separate inspection checked for private identities, secrets, local state, path collisions, control files and links to missing artifacts. Only synthetic email domains appeared in source literals. Automated scans can miss secrets and do not constitute a security audit.

## Platform limits and remaining release work

Windows-hosted mypy checked all 43 source files against Windows, Linux and Darwin targets. For each CPython minor from 3.11 through 3.15, a hash-checked, wheel-only uv dry run resolved 72 packages for Apple silicon with all extras and 52 for Intel macOS with web and PostgreSQL. The optional Agents SDK dependency on Intel macOS has a [known upstream limitation](deployment.md). Neither type checking nor dependency resolution executes on a Mac.

Native macOS, native Safari, mobile hardware, ARM images, provider-hosted inference, a hosted workflow run and a third-party security audit remain unverified. The service is designed for one trusted local operator. The preview includes no multi-tenant access controls or sandbox for arbitrary untrusted code. Read [security guidance](../SECURITY.md) before running external plugins or commands. Publishing a stable tag or registry package requires a separate release review.
