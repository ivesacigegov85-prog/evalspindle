# Candidate verification

**EvalSpindle 1.0.0rc1 · 2027-01-01 UTC**. This record separates tests performed during development from release checks still requiring an appropriate environment. No hosted CI minutes or commercial inference were used. Counts below describe separate runs. Do not add them together as independent test cases.

## Python and storage

| System | Interpreter | Check | Observed outcome |
| --- | --- | --- | --- |
| Windows x86-64 | 3.12.14 | Pytest with SQLite and a disposable PostgreSQL 18.7 database | 176 passed, zero skipped. 96.10% package and 98.41% core line and branch coverage combined. |
| Windows x86-64 | 3.11.18 | Locked full environment, SQLite | 175 passed, PostgreSQL check skipped |
| Windows x86-64 | 3.13.18 | Same SQLite run | 175 passed, PostgreSQL check skipped |
| Windows x86-64 | 3.14.11 | Same SQLite run | 175 passed, PostgreSQL check skipped |
| Windows x86-64 | 3.15.3 | Same SQLite run | 175 passed, PostgreSQL check skipped |
| Linux x86-64, emulated | 3.11.18 | SQLite, two invocations | 171 passed plus 4 review tests passed, PostgreSQL check skipped |
| Linux x86-64, emulated | 3.12.16 | Pytest with SQLite and PostgreSQL 18.7 in a separate test database | 176 passed, zero skipped in 414.90 s |
| Linux x86-64, emulated | 3.14.11 | SQLite, two invocations | 171 passed plus 4 review tests passed, PostgreSQL check skipped |

The Linux checks use x86-64 containers under QEMU on the same Windows machine. An earlier Python 3.12 exercise overlapped a container rebuild and timed out in the SDK transport fixture. Rerunning with separate build and test windows passed with the original timeout. Python 3.12.16 also passed an SQLite-only run of 171 checks with the dedicated database test skipped. On Python 3.11 and 3.14 the four [review tests](../tests/test_review.py) ran separately after the main suite. They cover archived exposure, replay and validation of damaged, duplicate or incomplete inputs.

The first compatibility pass caught a simultaneous SQLite WAL initialization error. A bounded retry now applies only to acquiring journal mode. A reader sharing the old journal and six simultaneous first writers have dedicated regression tests. Concurrent budget reservations use their own database transaction.

The optional [multi-process check](../scripts/check_concurrency.py) starts four independent Python processes against one disposable SQLite workspace. In one Windows run, 128 synthetic reservation attempts admitted exactly 23 holds, denied 105 and settled the accepted holds with zero remaining exposure. Each hold uses 100 simulated ledger units against a shared limit of 2,300. No model or payment provider participates.

The same worker function also ran against a newly created disposable PostgreSQL 18.7 database in a separate Windows harness. It produced the same 23 accepted holds and 105 denials. A direct query confirmed four runs, 23 settled rows and 1,150 simulated units after each hold was settled at half its reserved value. The command below uses SQLite.

The [SQLite backup example](deployment.md) rejected an existing destination. The restored copy passed the integrity check and reproduced all three saved reports covering 144 trials. A PostgreSQL custom-format dump restored into a second empty database. The sorted run and trial rows matched the originals byte for byte.

The [interruption exercise](../scripts/check_recovery.py) stopped a separate local worker without application cleanup after exactly 17 checkpoints. An early resume was denied. After the actual 45-second lease expired, a new CLI process resumed the same ID with its original baseline. Windows Python 3.12 with the installed wheel recovered 1,080 trials including 900 passes. Python 3.11 recovered 216 including 180 passes. The same exercise ran inside the network-disabled, read-only Linux container with a temporary writable directory. It recovered 108 trials with 90 passes. In all three checks the original 17 checkpoints were unchanged. Every single-trial replay matched the final report, all six re-exports matched, and the intentionally imperfect profiles still caused exit 1.

An initial cross-interpreter check found discrepancies of up to about 2.22 × 10⁻¹⁶ in reconstructed scores on Python 3.11. Weighted scores, check ratios and floating totals now use `math.fsum`. Counters retain integer precision. Each Windows interpreter listed above then restored all 144 trials from its own copy of the same SQLite database and produced the same 18 files. On every interpreter the [read-only checker](reports.md) also verified ten sets of six files, including two local model comparisons, the prompt control, two tool protocol runs and a mixed judge outcome. That reproduced five runs with all gates passing and five with gate failures. No rounding tolerance was added to the check. The five interpreters also rendered the same bilingual index from the ten saved sets, with identical UTF-8 bytes.

To repeat, follow [Contributing](../CONTRIBUTING.md). The PostgreSQL test needs a dedicated disposable database in `EVALSPINDLE_TEST_POSTGRES_URL`. A missing DSN skips that case. Enable both statement and branch coverage.

```sh
uv run --no-sync python -m pytest -q --cov=evalspindle --cov-branch --cov-report=term-missing --cov-report=xml --cov-fail-under=85
uv run --no-sync python -m coverage report --include="*/core/*"
uv run --no-sync python scripts/check_concurrency.py --workers 4
uv run --no-sync python scripts/check_recovery.py --repeats 10
```

## Offline controls and load

- Reference passed all 36 definitions. Quick passed 31 and Legacy passed 23. Replacing Reference with Quick triggers failures on `color-index`, `invoice-round`, `net-sales`, `rank-stores` and `tag-scan`. The case-normalization prompt example improves the targeted local fixture from zero to three successes in three trials.
- The [Windows profile](evidence/windows-sqlite.json) executed 36 synthetic tasks × 3 deterministic agents × 10 repeats, concurrency 8. In 10.1944 s it completed 1,080 trials with 900 passes, 180 intentional assertion failures, zero execution errors, no retries and perfect repeated outcome agreement. Wall throughput was 105.94 trials/s. Trial mean was 37.15 ms, p95 was 69.58 ms. Database restore took 0.5288 s.
- A [larger installed-wheel check](evidence/windows-2700.json) ran 25 repeats at concurrency 16 using the same profiles on Windows 3.12.14. It completed 2,700 trials in 24.0897 s with 2,250 passes, 450 expected failures, zero execution errors and perfect repeated outcome agreement. The p95 trial duration was 143.6908 ms. The measured restore took 1.4269 s. The synthetic workload incurred zero API fees. The test was run on a machine also emulating Linux.
- The profiler checks exact report recovery and byte-identical JSON re-encoding. The export tests separately compare all six rendered formats after restoring the same archive. Timings, timestamps and IDs change between executions. Two more 1,080-trial passes took 17.1149 s and 20.9281 s on the same host under different load. The last run on the revised scoring code also recorded 900 passes, perfect outcome agreement and zero execution errors. These are local observations with other workloads present, including a virtual machine.
- The [Chinese walkthrough](quickstart.zh-CN.md) ran from a fresh PowerShell environment. Starter passed 10/10, the extraction regression returned exit 1 and replay showed the recorded failure. Re-exporting the JSON reproduced all six files byte for byte. A finite local schedule ran Starter twice and passed both sets of ten.
- Rehearsed the [quality job](ci.md) offline against an exported Git tree with only core and development dependencies. The 36-trial baseline and 72-trial candidate passed. Quick returned exit 1 with five regressions. Both step summaries recorded their run IDs. A separate in-process HTTP fixture produced 35.8% estimated cost growth above the configured 30% limit. The default policy warned and the strict policy failed. This used simulated counters and incurred no charge.
- In a reduced Windows 3.12 environment with the web and PostgreSQL extras, 174 tests passed. The SDK and separate database tests skipped. Starlette warned that its TestClient is deprecating its fallback to `httpx`. The complete test environment includes `httpx2`.

```sh
uv run --no-sync python scripts/profile_local.py --repeats 10 --concurrency 8 --output artifacts/profile.json
uv run --no-sync python -m examples.quickstart
```

## Real and simulated integrations

| Path | What was exercised |
| --- | --- |
| Ollama and compatible HTTP | Actual CPU inference on loopback, with cloud features disabled. Both chat protocols returned the expected label. [Earlier measurements and the repeat](local-models.md) include task failures, blocked calls, malformed output with retained usage and 18 individual replay checks on the current Ollama runs. The case-sensitive pair produced a grade on one trial and an unavailable judge on the other. Neither overrode the objective outcome. |
| llama.cpp compatible HTTP | [Offline CPU experiment](local-models.md#two-turn-tool-use-with-llamacpp) with three prompts on Qwen2.5 1.5B. Identical task hashes, dependencies and model configuration for the matched runs. The earlier runner recorded 12 blocked repeats. Protocols 2 and 3 each passed 12/12 with exactly one tool result per trial. All 56 trials across five runs were replayed against their saved results. |
| Hosted protocol clients | OpenAI Responses, OpenAI Agents SDK, Anthropic Messages and Gemini wire behavior with controlled HTTP transports. The SDK runner executed against a mock endpoint and against llama.cpp. The [offline client check](evidence/local-protocols.json) also sent the Responses and Messages payloads to local endpoints. Each of these three paths returned the expected label with protocol 3. Live accounts, actual charges and hosted service availability remain unverified. |
| Third-party integration | Python callable, JSON command worker and installed `fruit` entry point. The fruit adapter invoked its tool once per trial and passed both repeats using a custom multiset grader. The installed CLI also ran the Python and command examples from a directory containing spaces and Chinese characters. Both returned 42 and reproduced all six files. |
| Pricing | Tests cover missing usage, cache splits, over-limit requests, unsettled holds, concurrent reservations, plan review and changed approval signatures. A real vendor invoice was never incurred or reconciled. |

The [temporary Studio review](reports.md#explore-a-folder-of-exports-in-studio) loaded ten archived report sets and their external baselines. The local HTTP service returned all 202 individually requested replay rows and all 60 downloads identically to the inputs. Comparisons of the same three prompts across the earlier and current tool protocol matched two tasks each. Chromium, Firefox and WebKit switched between the two executions and stepped through the before and after timelines. The service rejected a valid provider plan with HTTP 403. The original files and workspace were untouched.

The [recorded two-model experiment](local-models.md) was restored from a separate database copy with dispatch disabled. The full API response and each of its twelve single-trial replay responses matched the original JSON report, including public events, agreement and weighted scores. A browser check selected a regression and replayed the error. The only POST during inspection was the comparison request. The final run count was unchanged.

## Browser, installation and containers

- Ran the [report library](reports.md) offline on Chromium, Firefox and WebKit on Windows. Reviewed ten completed runs covering 202 trials and checked all 60 linked files. In each browser the reported pass rates and run IDs matched the original JSON, and a selected trial from every report expanded with the expected event count. Layout checks covered 320 to 1,280 pixels, both languages and both color schemes. No external resource request was observed.

- Built with Node 24.22.3, pnpm 11.25.0, TypeScript 7.1.2 and Vite 8.4.6. On Windows, the same seven Playwright cases passed in each of Chromium, Firefox and WebKit. Each browser used a new workspace. They exercise a real FastAPI server, the ten views, theme and locale changes, visual test creation, YAML import, comparison, a 144-trial export, read-only replay and pause/resume. Layout checks include 390, 768 and 1,280 pixel widths. Automated accessibility checks found no serious or critical issues on the tested dashboard. This is a limited scan.
- Built a source distribution and a wheel, then installed them independently without web or commercial SDK extras. The installed CLI wrote all six files, appended a step summary and returned 0 and 1 for the green and negative controls. Installed the web extra separately, loaded the bundled UI and OpenAPI schema, ran the documented HTTP example, stopped the service cleanly and read the same results after restart. Rebuilt the Studio in a separate exported checkout. All 14 Studio files matched byte for byte. The corresponding wheels and source archives had identical SHA-256 digests on the same Windows toolchain. See [release checks](release.md).
- Ran Linux x86-64 under QEMU using Alpine 3.25, Docker Engine 29.10.2 and Compose 5.8.1. Built the multi-stage image with a 10/10 Starter check. Both the default SQLite service and [PostgreSQL overlay](deployment.md) returned healthy with the application running as 10001:10001 and a read-only root. The final SQLite service recovered an existing run from each of seven earlier builds. PostgreSQL 18.7 recovered one from each of six earlier builds. Each service also completed a new run. For each of the fifteen HTTP checks, [the client](../scripts/smoke_api.py) verified the two repeats, tool results, gate and single-trial replay against the full report, then downloaded all six formats. Both application containers used image ID `sha256:3a7030d3e13ad5a679b3b76d7cfd6baeadd72572f1bc17bf4e6dc48a111f50ee` on this machine. Local image IDs may differ across builders. Emulation time is unsuitable for application performance claims.

## Cross-platform archive checks

Mounted the ten complete Windows report sets read-only in a Linux container with networking disabled. The image installation and an unpacked copy of the Windows wheel both reproduced all 60 files, the ten report objects and the bilingual index. The latter had SHA-256 `ca5779ad321a6ebd2a5444ebd9b9bf9d84a293d8b689b60b92f53a68935b106c` for this archive and layout. The unpacked wheel also ran Starter 10/10 in Linux and recovered its first trial.

The first cross-check found a missing `py.typed` marker in the Docker context. All 63 other package files matched. Added a build-time check for the marker and the Studio entry point. The [distribution checker](../scripts/check_release.py) rejected test copies missing the marker in either archive, a source archive missing `.dockerignore` and a build without the frontend. The unmodified, fully built packages passed. After the Docker allowlist correction, the [read-only comparison](release.md#compare-a-bundled-wheel-with-the-runtime-image) verified all 64 installed files against the Windows wheel, byte for byte. Running the same command with the marker removed from a disposable copy reported only `evalspindle/py.typed` and exited nonzero.

## Platform checks without a native Mac

Windows-hosted mypy ran for Windows, Linux and Darwin targets. A wheel-only resolution using uv 0.14.0 and the frozen hashes targeted CPython 3.11 through 3.15. Apple silicon resolved 72 packages including development tools and all extras. Intel macOS resolved 52 with web and PostgreSQL enabled. The all-extras check targeting Intel macOS with Python 3.13 failed on the optional Agents SDK dependency `cryptography` 51.0.1. See the [platform notes](deployment.md). Dry runs check package availability. They do not install or run the application on a Mac.

## Release gates still open

The [verification workflow](../.github/workflows/ci.yml) and [draft workflow](../.github/workflows/release.yml) passed local actionlint checks. They have not run on hosted GitHub runners during this handoff. The local Windows and emulated Linux checks cover the listed Python versions. Native macOS validation and review of the actual CI matrix remain release gates. No live commercial API, mobile hardware, native Safari, ARM container, multi-tenant security assessment, general untrusted-code sandbox or public release was verified. Review the [operating policy](../SECURITY.md) and [roadmap](../ROADMAP.md) before a stable tag.
