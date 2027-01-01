# Public preview acceptance criteria

The scored table below is the **original RC2 review**. For the newer release candidate, consult the [RC3 verification record](verification.md), [repeated-trial diagnostic](stability.md) and [package checks](release.md). The earlier score is not an independent rating of the new build.

This is a maintainer's checklist for a source preview. Define the checks before implementation. Each numbered check is worth one point. Award half only when a named part passed and another part remains unverified. Missing or failed checks earn zero. Require at least 9.5 out of 10 **in every section**. Attach commands and results before counting a pass. A data leak, unintended spend, lost history, failing required test or unresolved high-impact finding blocks publication regardless of the total.

The checklist measures work a maintainer can reproduce. It cannot establish product-market fit, independent security assurance, international adoption, willingness to pay or a stable release. Native macOS execution remains a separate [stable release condition](../ROADMAP.md).

## 1. Developer experience

1. A new virtual environment runs Starter without a key, Node or an external database.
2. A single command creates an editable task and local agent in a new directory and safely refuses collisions.
3. A developer can reproduce a failure, edit the agent and pass the same task.
4. Offline diagnostics distinguish a core install from a Studio install without printing credentials.
5. Both CLI and SDK execute a selected task from a file and from the catalog.
6. A user can create, validate, save and rerun a task through Studio.
7. A first-time user can move from an empty workspace to results and trace detail.
8. Invalid input and failed gates have distinct, tested exit codes.
9. Studio supports finding a failed trial, exporting it as part of a run and replaying it.
10. A clean environment opens a previous export without writing to the active ledger.

## 2. Engineering

1. Optional web, provider and database dependencies stay out of the core path.
2. Public Python types, the API contract and versioned task schemas agree with their implementations.
3. Agent, evaluator and tool extensions have runnable examples.
4. Workspaces start fresh and cleanup handles both normal and exceptional paths.
5. Timeouts, retries, checkpoints and cancellation have observed failure paths.
6. SQLite and PostgreSQL upgrade from existing data with a working recovery path.
7. Concurrent budget holds respect limits across independent workers.
8. Secret handling, command isolation limits and local origin checks have negative tests.
9. Immutable inputs and dependency locks support reproducible distributions.
10. The installed wheel and non-root, read-only container agree on runtime files and behavior.

## 3. Test evidence

1. Package line and branch coverage combined reaches 95%. Core reaches 95% independently.
2. Windows runs the full local suite with PostgreSQL and Linux runs the same database checks.
3. Supported Python versions pass the local compatibility matrix. Check macOS dependency resolution and type analysis separately from native execution.
4. Chromium, WebKit and Firefox complete first-use and existing-run paths.
5. Automated accessibility checks cover all ten pages. Keyboard and narrow-screen navigation are exercised.
6. Every bundled case passes a reference and rejects a negative control or a deliberately wrong answer.
7. At least two provider interfaces have offline contract tests. Document the scope of real local inference separately.
8. A sustained workload and independent-process budget check have measured results.
9. Round-trip all six exports and reject damaged evidence. Check the previous release candidate's files.
10. Reproduce one blocking and one passing CI policy without hosted execution.

## 4. Open-source readiness

1. A current name and competitive review cites upstream documentation, repositories and licenses.
2. License, dependency notices and data provenance ship with the source.
3. Contributors can find conduct, security, issue, PR and first-task guidance.
4. Run the documented contributor setup, lint, typing, schema and catalog checks.
5. Check a community contribution path without installing untrusted code.
6. Validate the CI and release workflow definitions and local artifact checks.
7. Check docs links and execute the getting-started examples.
8. Changelog and roadmap distinguish preview work from released versions.
9. Inspect the complete intended public tree for secrets, local state and personal information.
10. Confirm a clean root, no personal commit email, matching source tree and independent archive before opening access.

## 5. Evaluation value

1. Run at least 30 synthetic tasks across the promised 12 families with independent assertions.
2. Pair identical tasks by ID and content. Report added, removed and changed definitions.
3. Reveal configuration changes and separate regression detection from claims of causality.
4. Weight tasks equally across different repeat counts and expose agreement separately.
5. Provide a reproducible sensitivity interval and explicit small-sample behavior, checked on known cases.
6. Tie observed losses to specific task traces and failed checks.
7. Explain cost and quality tradeoffs, including missing measurements and zero-cost cases.
8. Distinguish replay from rerunning with a tested no-dispatch path.
9. Keep model judgment separate from objective checks and account for judge usage.
10. Make the same numerical comparison available in SDK, CLI, API and Studio.

## 6. International usability

1. Provide English and Simplified Chinese entry points with runnable commands.
2. Document all public workflows in English with limitations and recovery steps.
3. Both languages cover first use, comparison, budget guidance and trace review.
4. Locale and color choices persist and remain usable in both themes.
5. International text survives task import, execution and report round trips.
6. Test narrow screens and desktop layouts for truncation and horizontal overflow.
7. Provide a captioned visual walkthrough backed by a real run and a text alternative.
8. Use local fonts and assets. Check ordinary offline use for external requests.
9. Distinguish currencies, percentages, percentage points, time units and unavailable values.
10. Include executable shell instructions for Windows and Unix users.

## 7. Team adoption and operating costs

1. Provide a scoped team pilot with explicit ownership, baseline selection and stop criteria.
2. Show a reproducible policy gate for release decisions and a separate warning for cost growth.
3. Quote before billable dispatch and demonstrate refusal for absent or mismatched approval.
4. Test per-task, run, daily, token, concurrency and timeout constraints.
5. Record dated price sources and preserve incomplete usage and unresolved holds.
6. Project spend for a user-entered workload with assumptions and explicit unknowns.
7. Produce a portable decision brief without exporting raw conversations.
8. Document deployment, access boundaries, backup, restore and rollback for a local team.
9. Give operators a troubleshooting path for failed gates, incomplete jobs and ambiguous spend.
10. Provide an adoption worksheet using measured inputs, with no claims about savings or demand.

## Results

**RC2 · 2027-01-01 UTC · Maintainer review at source freeze.** The numbers below count checklist items. They are specific to this local source preview. Each row links to the record of the checks and to the material needed to repeat or inspect them. A full row covers the ten checks above, within their stated scope. It says nothing about the probability that the software is defect-free.

| Section | Points / 10 | Evidence for the numbered checks |
| --- | ---: | --- |
| Developer experience | 10 | 1–5, 8, 10 · [Clean installs and CLI](verification-rc2.md#installation-and-developer-workflows), [first project](../tests/test_getting_started.py), [review](../tests/test_review.py). 6–7, 9 · [Browser paths](verification-rc2.md#browser-and-archived-evidence) and [tour](walkthrough.md). |
| Engineering | 10 | 1–3 · [Installation](verification-rc2.md#installation-and-developer-workflows), [schemas](schemas/), [example plugin](../examples/extension/). 4–8 · [Engine and storage](verification-rc2.md#engine-and-storage), [boundaries](../tests/test_boundaries.py), [privacy](../tests/test_privacy.py). 6, 9–10 · [Upgrade, recovery and package parity](verification-rc2.md#deployment-and-distribution). |
| Test evidence | 10 | 1–3, 6, 8 · [Platform matrix](verification-rc2.md#engine-and-storage), [platform limits](verification-rc2.md#platform-limits-and-remaining-release-work), [load](verification-rc2.md#sustained-workload). 4–5, 9 · [Browser and archive checks](verification-rc2.md#browser-and-archived-evidence), [tamper cases](../tests/test_check_report.py). 7, 10 · [Local models and fixtures](verification-rc2.md#real-local-inference-and-provider-boundaries), [policy exercise](pilot.md). |
| Open-source readiness | 9.5 | 1–3, 8 · [Research](../COMPETITOR_ANALYSIS.md), [license](../LICENSE), [notices](../web/public/NOTICE.txt), [community guidance](../CONTRIBUTING.md), [changelog](../CHANGELOG.md), [roadmap](../ROADMAP.md). 4–7, 9 and local part of 10 · [Contributor and source checks](verification-rc2.md#contributor-and-source-checks) and [release procedure](release.md). |
| Evaluation value | 10 | 1–5 · [Controls](../scripts/check_controls.py), [pairing tests](../tests/test_analysis.py), [regression cases](../tests/test_regression.py). 6–10 · [First differences](../tests/test_differences.py), [recorded decision](evidence/rc2-contrast.md), [tool use and judging](local-models.md), [API](../tests/test_api.py), [browser decisions](../web/tests/decision.spec.ts). |
| International usability | 10 | 1–3, 7, 9–10 · [Documentation index](README.md), [Chinese walkthrough](quickstart.zh-CN.md), [captioned recording](walkthrough.md), [deployment](deployment.md). 4–6, 8–9 · [Browser checks](verification-rc2.md#browser-and-archived-evidence), [Studio workflows](../web/tests/), [report checks](../tests/test_reports_cli.py). |
| Team adoption and operating costs | 10 | 1–2, 7, 9–10 · [Pilot](pilot.md) and [sample decision](evidence/walkthrough.md). 3–6 · [Provider tests](../tests/test_providers.py), [pricing](pricing.md), [workload projection](analysis.md#project-spend-without-calling-a-provider). 8–9 · [Deployment and recovery](deployment.md) and [operating limits](../SECURITY.md). |

**Lowest section score at freeze · 9.5/10.** For item 4.10 the local rehearsal verified an independent root and matching tree. The final remote checkout can only be inspected after the reviewed files are committed. The remaining half point is deliberately unclaimed here. Before changing visibility, a maintainer must verify the remote root, both email fields, the full tree, archive separation and removal of any temporary access. A failed check stops publication.

This checklist has no independent reviewer. Repeat the [validation commands](verification.md) for the revision you plan to use. The [stable release conditions](../ROADMAP.md#before-a-stable-tag) still apply.
