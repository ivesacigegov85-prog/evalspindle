# Roadmap

The early milestones describe the sequence of development. Check [GitHub releases](https://github.com/ivesacigegov85-prog/evalspindle/releases) for available builds and [the changelog](CHANGELOG.md) for differences.

| Milestone | Scope | Evidence to review |
| --- | --- | --- |
| v0.1.0 | Core Python package, YAML/JSON definitions, Typer CLI, isolated local agent, Starter 10 and deterministic graders | Install without web dependencies, run a green control, then inspect an intentionally failing variant |
| v0.2.0 | Multiple adapter protocols, metering, Studio, API, SQLite, PostgreSQL and six export formats | Protocol fixtures, explicit quote and consent, ledger races, browser and HTTP round trips |
| v0.3.0 | Visible replay, prompt revisions, comparisons, regressions and GitHub checks | Changed task exclusions, paired failures, policy exits and a no-dispatch replay |
| v1.0.0 | Core 36, extension API, original data, internationalization, Compose, documentation and repeatability | [Candidate validation](docs/verification.md), clean package installs, real supported OS checks and maintainer sign-off |

## Release candidates

RC2 introduced a guided first failure, a portable review command, paired decisions, cost scenarios and the first observable difference. RC3 adds [repeatability diagnostics](docs/stability.md), per-event links, safer metering and stronger checks for saved evidence. Review the [preview criteria](docs/readiness.md) and [verification record](docs/verification.md) before adopting a candidate.

## Before a stable tag

1. Review empty workspace startup and non-destructive upgrade with both databases. Check backup and recovery guidance with the target platform.
2. Verify the [CI matrix](.github/workflows/ci.yml) on all target platforms, especially macOS. Inspect failure handling, browser keyboard navigation and packaged notices.
3. Recheck provider contracts, model availability and effective prices. Record independently authorized live checks separately. Do not require a paid account to validate a release.
4. Review [scope and risk](SECURITY.md), [release steps](docs/release.md), component licenses and final checksums with a maintainer. Publishing requires a separate decision.

## After stable

The next priorities are a forward-compatible storage migration tool, a documented standalone sandbox protocol for general code tasks, analysis of repeat-level uncertainty beyond the current task-mix interval, and optional additional locales. Multi-tenant hosting and a remote marketplace service have no scheduled delivery date. Contributions should begin with a measured use case and an offline test.
