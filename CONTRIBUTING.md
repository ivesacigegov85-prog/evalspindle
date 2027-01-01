# Contributing to EvalSpindle

A useful change makes a developer's evaluation decision easier to verify. Start with [small contribution ideas](docs/good-first-issues.md), [architecture](ARCHITECTURE.md) and the [code of conduct](CODE_OF_CONDUCT.md).

## Set up

Use Python 3.12, uv 0.14.0 and, for Studio, Node 24 with pnpm 11.25.0. Work in a new branch from main.

```sh
uv sync --frozen --all-extras --python 3.12
uv run --no-sync python -m pytest -q --cov=evalspindle --cov-branch
uv run --no-sync python -m coverage report --include="evalspindle/core/*" --fail-under=85
uv run --no-sync ruff check evalspindle tests examples marketplace scripts
uv run --no-sync ruff format --check evalspindle tests examples marketplace scripts
uv run --no-sync mypy evalspindle
uv run --no-sync python scripts/check_catalog.py
uv run --no-sync python scripts/check_controls.py
uv run --no-sync python scripts/check_docs.py
uv run --no-sync python scripts/check_concurrency.py --workers 4
uv run --no-sync python scripts/schemas.py
```

PostgreSQL tests skip unless `EVALSPINDLE_TEST_POSTGRES_URL` points to a dedicated disposable database. Never use a production database. On Intel macOS replace `--all-extras` with `--extra web --extra postgres` and expect the optional SDK tests to skip. See [platform notes](docs/deployment.md). The default tests use synthetic tasks and controlled transports. No paid credentials are required. For a trusted checkout, `python scripts/check_docs.py --exercise` runs curated Python examples in temporary storage.

The [control check](scripts/check_controls.py) requires a successful reference, a rejected non-answer and a rejected near miss on every Core task. A near miss keeps the reference tool behavior and changes the returned value. A schema violation, execution error, timeout or policy block cannot stand in for an incorrect result. For a Core task with tools the script also copies the successful answer without performing the actions. Keep the task's required tool sequence explicit. Extend `change_answer` for new output shapes and use a valid but wrong expression for a numeric code task.

For worker and storage changes, run `uv run --no-sync python scripts/check_recovery.py` as a separate integration exercise. It creates an isolated SQLite database, interrupts its own disposable worker after 17 commits and waits for the normal lease to expire. The installed CLI then resumes the same run with an external baseline. The script checks the first checkpoints, each replay, all exports and the intentionally failing quality exit. Use `--repeats 10` for 1,080 trials.

```sh
pnpm --dir web install --frozen-lockfile
pnpm --dir web check
pnpm --dir web build
pnpm --dir web exec playwright install --only-shell chromium
uv run --no-sync pnpm --dir web test
```

Use Playwright's `--with-deps` option on a clean Linux CI runner where system dependencies are absent. Each browser run uses a fresh SQLite file, forces model dispatch off and starts a loopback service.

Run the full Playwright suite on Firefox and WebKit when changing navigation, accessibility or layout. Run the suites in sequence because they share the same loopback port.

```sh
pnpm --dir web exec playwright install firefox webkit
uv run --no-sync pnpm --dir web exec playwright test --browser=firefox
uv run --no-sync pnpm --dir web exec playwright test --browser=webkit
```

## Design and review

1. Open an issue for a new wire contract, storage migration or pricing policy. Explain the decision, compatibility impact and smallest reproducible scenario.
2. Keep CLI, SDK and Studio aligned. Do not move core behavior into the browser. Include English and Chinese interface text. Add keyboard and narrow-screen coverage for new flows.
3. Add a positive and a negative test. Include missing usage, interrupted execution and a redaction case for adapters. Keep branch-inclusive coverage at 85% or higher. Test changed gates against a known regression.
4. Document sources, dates, license and uncertainty. Review task references independently of model output. Follow [marketplace guidance](marketplace/README.md) for contributed benchmarks, data, graders and templates.
5. Update [the change log](CHANGELOG.md) for user-visible changes. Regenerate affected editor schemas with `python scripts/schemas.py --write`. Submit a small pull request with commands and observed results. Do not commit credentials, local databases, test artifacts or compiled frontend assets.

Contribute only work you have the right to license. Unless a separately documented third-party license applies, contributions use the repository's MIT license. Preserve third-party attribution.
