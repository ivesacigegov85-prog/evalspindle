# Design decisions

## 001 · Identity

Use **EvalSpindle**, command and import `evalspindle`. AgentBench is already used by multiple agent evaluation projects. Search is a collision screen, not legal clearance. Do not assume package or domain ownership.

## 002 · Evidence and consent

No model account is a prerequisite. Use independent synthetic fixtures, deterministic checks, public observable events and real measured timings. Unreported usage stays null. No paid connection without a preflight quote, bounded limits and explicit approval. Keep any judge assessment separate from objective assertions.

## 003 · Scope of trust

The default workload manipulates only disposable synthetic state. Imported definitions are data. Executable Python, local commands and plugins require deliberate registration by an operator. Restrict the browser to safe local workloads and exclude arbitrary command execution, credentials and configuration of new network targets from its request surface.

## 004 · Verifiers and tool isolation

Use a fresh in-memory POSIX-style namespace per attempt. The demo receives observations from mediated tools. It cannot read expected results or grading rules. Restrict built-in implementation and repair tasks to arithmetic expressions (also one-return solve functions), interpreted through an allowlist with bounded numbers and syntax. This supports unit checks on arbitrary model text without executing Python source. Arbitrary programs belong in external sandboxes.

## 005 · Comparability

Identify a task by ID plus a digest of the normalized definition. Repeats measure modal outcome agreement. A measured zero fee is different from unavailable billing. A budget hold is different from reported spend. Preserve both separately.

## 006 · Interface and deployment

Keep the Python core install independent of the web server, browser build and model SDK. A wheel built with the Studio assets can serve them locally with the web extra. Serve a single-user workspace on loopback. Use one API process per workspace. All ten demo history entries come from actual offline runs when the operator enables the walkthrough in an empty database.

## 007 · Release gates

Use 1.0.0rc1 for validation. Stable release requires evidence on the supported OS matrix and a maintainer decision. Prepare build and release workflows in the repository. Keep the initial transfer private and skip CI on that commit to avoid consuming hosted minutes without authorization.

## 008 · Baselines and configuration changes

Pair by task identity and normalized definition. The first agent supplies the internal baseline. An explicit external comparison takes precedence in gate evaluation. Save the external comparison with the run so re-export does not require the old database. Display observed settings, version and digest changes without claiming those changes caused a regression.

## 009 · Local model consent

Run HTTP transports only after review, including loopback requests. A compatible endpoint can specify a zero price only on loopback. Never send a general compatible API credential to loopback by default. Command workers and Python plugins remain trusted extensions outside the HTTP transport controls.

## 010 · Resuming a comparison

Check the archived trial matrix against its manifest before treating a completed report as a baseline. Save the baseline report digest and selected agent pairs separately from the execution signature. A resume must match both. The digest detects accidental changes to the supplied artifact and carries no claim about the trustworthiness of its origin.

## 011 · Usage survives invalid output

Real local inference produced a tool envelope with an array where the protocol required a JSON object. Reject the action, record the visible sanitized envelope and account for usage independently. A malformed answer can still incur a charge. A missing response or unreported metering still leaves the appropriate hold.

## 012 · Concurrent first open

On SQLite, a journal-mode upgrade may encounter an immediate lock conflict despite the busy timeout. Bound the retry to enabling WAL before the schema transaction starts. Never replay a budget write to recover from a transaction failure.

## 013 · Reconstructing decisions

Reuse the same scoring, comparison and gate functions when checking archived evidence. Require a complete trial matrix and the pinned baseline to reconstruct an external decision. Never run an adapter or grader plugin to verify a file. Return success for a faithfully reproduced failed decision and keep the original run's quality status separate.

Cross-interpreter tests exposed floating-point differences in the last bits of a weighted score and a time delta. Use `math.fsum` for the affected floating-point sums and preserve exact integer token counts. Compare each saved file with the original renderer byte for byte. A consistency check cannot authenticate the source.

## 014 · Score evidence during replay

Individual checkpoints are written before repeat agreement is known. Replay loads the exact run, agent and task group, applies the same finalization as a report with the original plan weights, and returns only the selected repeat. Avoid a wildcard match on identifiers. Do not rewrite checkpoints, load adapters or dispatch inference. Label the assertion count and the weighted diagnostic separately. A repeatable error remains an error, even with perfect stability.

## 015 · Tool visibility after spending the limit

An offline two-turn experiment exposed an inconsistent prompt. The runner enforced one allowed action yet continued to offer the tool after the first observation. Hide exhausted tools across all adapter types and request a final answer on the last text turn. Keep the independent dispatch check and record denied attempts. Carry the turn protocol in the quote, checkpoint identity, environment and comparisons. A protocol change requires a new review and a fresh run. Completed evidence remains unchanged.

## 016 · First turn without tools

The local Responses, Messages and Agents SDK checks all produced a request for an unavailable copy action. Protocol 3 removes the example action envelope whenever there are no available tools. Keep the recorded experiments under their original identities, including the earlier protocol 2 measurements. The evidence separates successful HTTP parsing from objective task success. A local compatibility server cannot establish vendor service behavior.

## 017 · Review exported evidence in an ephemeral database

Opening archived runs should leave the user's active jobs, spending reservations and history alone. Check every file against a complete export, resolve any external baseline by its recorded identity and recover the reports in a new in-memory store. Compare the loaded objects to the originals before serving them. Preserve each report's historical exposure separately from the temporary workspace ledger. Disable model dispatch for the entire session, including when the environment enables it elsewhere. New local examples disappear at exit unless exported. Consistency checks detect discrepancies within trusted inputs. They cannot establish who produced the files.

## 018 · Keep derived analysis separate from the trial record

New summaries should work on existing completed reports without rewriting old decisions, changing their format or making new inference requests. Pair the same task hashes. A task with more repeats still gets a single vote. Describe sensitivity to the task mix separately from agreement across repeated outputs. Propagate unknown cost and unresolved exposure into any planning scenario.

## 019 · Publish an independent source snapshot

For a public preview, keep development history separate and private. Build a fresh repository from the exact reviewed tree, use a GitHub no-reply identity, verify author and committer and check the complete set of published refs. Keep the archive remote distinct from the public remote. A public source preview does not create a stable tag or publish packages.

## 020 · Identify differences by event pointers

For each task with a lower success rate, show the earliest passing baseline repeat beside the earliest failing candidate repeat. Compare public actions in order. Exclude clocks, administrative events, token counts and any private content. An observed difference is a starting point for debugging. It cannot identify a cause. Keep only indices, kinds, rule categories and task identifiers in portable decisions. Fetch the underlying events only when a reviewer opens a trace.

## Measure repeatability separately from correctness

A task can always fail or produce several acceptable answers. Report both the observed pass count and the share of identical recorded outcomes, separately for each agent and task. Count a group as intermittent only when both a pass and a non-pass were observed. A repeatability check cannot replace a minimum-success gate. Keep single observations visibly unmeasured. Link to real trial numbers and exclude raw answers and traces from the portable summary.

## Separate local candidate publication from hosted stable builds

Only numeric three-part stable tags trigger the hosted draft workflow. A candidate uses the locally verified source, wheel, source distribution and hashes. A two-build comparison and an independent downloaded copy make it possible to identify exactly which bytes were tested. Top-level documents are explicit in the source manifest because a recursive Markdown match can collect local trial reports.
