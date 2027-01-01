# Verifying EvalSpindle 1.0.0rc3

**Release candidate · 2027-01-01 UTC** · [RC2 measurements](verification-rc2.md) · [RC1 measurements](verification-rc1.md) · [Release checklist](release.md)

This record describes local tests. The machine was shared with browser, packaging and Linux emulation workloads. Timings are observations from these runs. Repeated invocations, browser projects and Python versions overlap in coverage. Do not add them together as independent test cases.

## Engine and storage

| Host | Python | Storage | Pytest |
| --- | --- | --- | --- |
| Windows x86-64 | 3.12.14 | SQLite and PostgreSQL 18.7 | 270 passed, zero skipped, 100.50 s. A second local invocation passed all 270 in 138.34 s. |
| Windows x86-64 | 3.11.18 | SQLite | 269 passed, one PostgreSQL skip, 95.47 s |
| Windows x86-64 | 3.13.18 | SQLite | 269 passed, one PostgreSQL skip, 96.83 s |
| Windows x86-64 | 3.14.11 | SQLite | 269 passed, one PostgreSQL skip, 146.02 s |
| Windows x86-64 | 3.15.3 | SQLite | 269 passed, one PostgreSQL skip, 57.29 s |

Combined statements and branches reached **96.57%** in the package (3,246 statements and 1,130 branches) and **98.57%** in `evalspindle/core` (1,045 statements and 352 branches). The repeatability module had no missing statements or branches. Both Windows 3.12 runs measured the same percentages. Each used a separate, disposable PostgreSQL database. To repeat these checks, set `EVALSPINDLE_TEST_POSTGRES_URL` only to an empty test database. A missing URL skips that backend.

```sh
uv sync --frozen --all-extras --python 3.12
uv run --no-sync python -m pytest -q --cov=evalspindle --cov-branch --cov-report=term
uv run --no-sync python -m coverage report --include="evalspindle/core/*" --fail-under=85
uv run --no-sync python scripts/check_controls.py
uv run --no-sync python scripts/check_concurrency.py --workers 4
uv run --no-sync python scripts/check_recovery.py --repeats 10
```

The [engine controls](../tests/test_engine_hardening.py) cover dispatch preconditions, malformed provider replies with real usage fields in the fixture, partial token counts, version identity, retries and cleanup. The [evidence controls](../tests/test_evidence_hardening.py) exercise ties, new-task holds, changed prices and inconsistencies in saved trials. The [repeatability tests](../tests/test_stability.py) cover disagreement, persistent errors, distinct valid answers, a single observation, policy boundaries, incomplete matrices, CLI exit codes, HTTP parity and file safety.

## Installation and developer workflows

The [English guide](../README.en.md) was exercised in a temporary directory with credentials removed. Starter passed 10/10. The original and normalized prompt fixtures passed 0/3 and 3/3. A counter dropped the last batch once, returned 31 and passed 3/4. The enforced repeatability command rejected it with exit 1. Replay selected the actual second trial. Core passed 108/108 at three repeats, including the separate consistency check. Both the Python and command adapters completed. The provider plan was quoted only.

In an isolated wheel installation, the CLI ran with no optional server or provider SDK. Reference passed 36/36. Quick passed 31/36, reported five losses and returned exit 1. Single trials required repeatability review. A repeated control passed. The generated project reproduced a defect and its repair. Installing the web extra exposed 17 OpenAPI paths. Two HTTP checks verified the same stored run before and after restarting the service, including repeatability, replay and six report formats. See [the distribution checklist](release.md) for commands.

## Real local inference and provider boundaries

The local CPU measurements in [the model experiment](local-models.md) were collected with earlier candidates. RC3 read the original archives without contacting the models. In the two-thread run it found a mixed result in `examples / remaining-ribbons`, with trial 1 passing and trial 2 unsuccessful. The other five pairs passed both trials. Compare [the diagnostic table](evidence/rc3-stability.md) with [the Studio panel](images/stability.png).

Protocol fixtures exercise provider response handling. They do not establish current model access, provider pricing or billing. No commercial inference, hosted runner or model download is required for the regression suite.

## Browser and archived evidence

```sh
pnpm --dir web install --frozen-lockfile
pnpm --dir web check
pnpm --dir web build
uv run --no-sync pnpm --dir web exec playwright test --browser=chromium
uv run --no-sync pnpm --dir web exec playwright test --browser=firefox
uv run --no-sync pnpm --dir web exec playwright test --browser=webkit
```

Playwright uses local services, an empty workspace and a workspace populated by offline execution. The [inspection tests](../web/tests/inspection.spec.ts) cover keyboard and touch interaction, slow trials, deep links and paired comparisons. The [repeatability checks](../web/tests/stability.spec.ts) exercise the two languages, the all-pairs download, filters and exact trial navigation. Automated accessibility scans sample all ten pages in both themes. They cannot replace manual testing with assistive technology.

| Browser engine on Windows | Full suite | Time reported by Playwright |
| --- | ---: | ---: |
| Chromium | 16 passed | 2.5 min |
| Firefox | 16 passed | 6.6 min |
| WebKit | 16 passed | 3.7 min |

The first WebKit run passed 15 tests. A keyboard assertion expected the last native radio button to wrap on Right Arrow. An isolated HTML control reproduced the different platform behavior. After switching the assertion to test both adjacent directions, the full WebKit suite passed. The application code stayed unchanged.

| Evidence opened on Windows | Reports | Replayed trials | Identical files |
| --- | ---: | ---: | ---: |
| RC1 | 10 | 202 | 60 |
| RC2 | 4 | 38 | 24 |
| Fresh RC3 | 2 | 252 | 12 |

All 96 regenerated files and 492 recorded trial replays matched. The [prior decision](evidence/rc2-contrast.md) also matched all 1,376 bytes. See [the measured counts](evidence/rc3-archives.json). Internal consistency cannot authenticate the original author of an archive.

## Sustained workload

The grading controls accepted 36 references, rejected all 36 unrelated answers, all 36 near misses and all 12 valid answers that skipped required tools. Four processes attempted 128 budget holds. The ledger admitted 23, denied 105 and finished with none unresolved.

The [local profile](evidence/rc3-profile.json) used 36 tasks, three deterministic profiles, ten repeats and eight workers. In one 1,080-trial invocation, 900 passed, 180 deliberately failed, and no execution errors occurred. The runner measured 79.13 trials/s, 95.91 ms at the 95th percentile and 0.715 s to reopen the report. Separately, the recovery script interrupted a 1,080-trial run after 17 checkpoints, waited for the 45-second lease, resumed it and checked every original checkpoint, replay, export and failed quality gate.

```sh
uv run --no-sync python scripts/profile_local.py --repeats 10 --concurrency 8
```

## Deployment and distribution

A local packaging rehearsal intentionally left the six example reports in the working tree. The first source archive included two nested Markdown reports. The package checker rejected it. After restricting top-level documents, the source archive contained every tracked file at the rehearsal point and no unexpected files. A separate negative control added a synthetic Markdown report to a copy and the release check refused that copy.

The source distribution installed into a second core-only environment and passed the same CLI smoke test. A disposable Linux x86-64 guest validated both Compose configurations and started a non-root service from the wheel with a read-only root and all Linux capabilities dropped. The wheel check uses a temporary Compose override with the Python test image. The default multi-stage build uses the Node and Python stages in [Dockerfile](../Dockerfile). These are separate checks.

Use the [local build procedure](release.md) for two independent distributions. The final artifact hashes and the final status of emulated Linux checks belong in the [release notes](https://github.com/ivesacigegov85-prog/evalspindle/releases/tag/v1.0.0rc3), outside their own source tree. The previous complete two-backend container and recovery rehearsal is documented [for RC2](verification-rc2.md#deployment-and-distribution).

## Contributor and source checks

```sh
uv lock --check
uv run --no-sync python scripts/check_catalog.py
uv run --no-sync python scripts/schemas.py
uv run --no-sync python scripts/check_docs.py --exercise
uv run --no-sync ruff check evalspindle tests examples marketplace scripts
uv run --no-sync ruff format --check evalspindle tests examples marketplace scripts
uv run --no-sync mypy evalspindle
```

Run `actionlint` on both workflows. Check source history, email fields and distribution contents before sharing. Archive exports, credentials and local workspaces stay out of the repository.

Ruff checked the code and formatting of 87 Python files. Windows-hosted mypy checked 45 package modules for Windows, Linux and Darwin. The offline lock check, catalog validation, schema comparison and local workflow lint passed.

For each minor version from Python 3.11 through 3.15, hash-constrained, binary-only dependency dry runs resolved 72 packages for Apple silicon with all extras and 52 for Intel macOS with web and PostgreSQL, including development dependencies. The all-extras Intel check on Python 3.11 failed because the pinned `cryptography` dependency lacks a compatible binary. See the [deployment notes](deployment.md) before choosing the optional Agents SDK on this platform.

## Platform limits and remaining release work

Native macOS, native Safari, physical mobile devices, ARM images, live commercial inference, hosted Actions and an independent security review have no RC3 result here. Windows-hosted static analysis for Darwin is distinct from native execution. Model credentials remain optional. Studio targets a trusted, single-user loopback environment. Review the [security policy](../SECURITY.md) and [stable release conditions](../ROADMAP.md#before-a-stable-tag).
