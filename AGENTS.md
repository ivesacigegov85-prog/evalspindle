# Working in this repository

Read [PROGRESS.md](PROGRESS.md) first when resuming work. Check [TASKS.md](TASKS.md), [PROJECT_PLAN.md](PROJECT_PLAN.md), [DECISIONS.md](DECISIONS.md) and `git status` before changing files. Preserve unrelated changes. Record checkpoints, commands that failed, subsequent fixes and any remaining release gates. Never describe a planned run as a completed one.

## Project map

- Keep `evalspindle/core`, `runners`, `storage` and `evaluators` usable without FastAPI, browser assets, a provider account or a particular SDK.
- A task exposes only a Turn to the agent. Keep expected values and grading rules out of that contract. Use synthetic state for tools. Keep each retry independent.
- Provider code in `evalspindle/adapters` must choose public content explicitly. Never request or retain private reasoning. Missing measurements remain null through storage, UI and exports. Check budgets before dispatch, including judge calls.
- Version edited benchmarks, plugins and prompts. Do not compare a changed task as if its definition were identical. Keep human and model verdicts separate from deterministic grading.
- Keep CLI and API behavior aligned with the Python engine. Update English and Chinese UI text together. Charts and screenshots must use real measurements. Generated Studio files belong in distributions and stay out of Git.
- Check [security](SECURITY.md) before handling private inputs or changing execution boundaries. Do not commit secrets, traces, personal data, local state, downloaded models or developer environments.

## Verification

Use the [contributor commands](CONTRIBUTING.md) and [release checklist](docs/release.md). Start with focused tests and run the full affected suites before handoff. Keep the frozen lockfiles synchronized. Regenerate model schemas when wire fields change. Exercise an intentionally failing case as well as a passing case. Keep the 85% coverage threshold. For deployment changes verify health, a real run, the six reports and persistence.

Use offline fixtures and mock HTTP transports by default. Do not dispatch paid jobs, grant account access, send outside messages, publish a release or change repository visibility without explicit authorization. No agent can sign off on a check that did not run.
