# Evidence, reports and reproducibility

Use `evalspindle run core -o artifacts/current` to capture evidence from execution. `evalspindle export artifacts/current/report.json -o artifacts/restored` re-renders the saved run. No adapter is constructed for model execution during export. Avoid editing report files in place.

| File | Best use | Scope |
| --- | --- | --- |
| `report.json` | Archive and interchange | Full versioned envelope with sanitized manifest, trial events, objective checks, optional verdicts, costs, exposure and comparisons |
| `report.html` | Standalone review | Per-agent metrics and gates, task differences, expandable evidence and visible timeline. No CDN or script. |
| `report.md` | Review notes | Trial and agent tables, score distribution, configuration changes, context and limitations |
| `report.csv` | Analysis | One row per trial with run metadata. Nested fields are JSON. Unknown numeric values use N/A. Formula-like cells are prefixed for spreadsheet safety. |
| `report.xml` | JUnit consumers | One testcase per trial. Failed assertions are failures. Runtime errors, timeouts, blocks and cancellations are errors. Context appears in suite properties. |
| `report.github.md` | GitHub Actions summary | A compact report with up to 80 trial rows, failures first. Full evidence belongs in the accompanying artifact. |

The JUnit results encode objective trial outcomes. A policy may allow some failures or promote warnings. Use the CLI exit status for a merge decision. Review exports before sharing. Summaries can contain task names, prompt text, inputs, simulated state and visible responses.

## Verify a saved report without an agent

For a compact real example, compare the [recorded public actions](local-models.md#one-extra-field-changed-the-result) with the [downloaded brief](evidence/rc2-contrast.md). The brief records event pointers for follow-up. Keep the original reports if you need to open those events later.

Use the installed `verify` command or the [checkout script](../scripts/check_report.py). Keep the original six files together. Prefer the same version of EvalSpindle. Supply the exact JSON baseline if the run compared against a prior report. These commands use the examples in the [CI guide](ci.md).

```sh
evalspindle verify artifacts/baseline
evalspindle verify artifacts/good --baseline artifacts/baseline/report.json
evalspindle verify artifacts/bad --baseline artifacts/baseline/report.json
```

The checker validates a complete task matrix and task fingerprints, recalculates outcome agreement, weighted scores, summaries, paired comparisons and gates from the recorded data, then compares all six files byte for byte. The last command should print **Recorded quality gate failed** and return 0. The failed gate was reproduced successfully. Exit 1 indicates an inconsistency, missing evidence or unreadable input. Keep using the original run's exit code to enforce quality.

Use this check with trusted exports. It never loads a plugin, grades raw model text again, contacts a provider or writes to the database. A task whose definition was redacted can no longer reproduce its original fingerprint. Formatting changes, line ending conversion or different toolchains can also prevent byte comparison. A consistent set of exports cannot prove its origin or the truth of the recorded observations.

## Browse several results offline

After following the [local CI example](ci.md) and checking its three reports, use the [library template](../marketplace/templates/gallery.py) from the repository root with EvalSpindle installed.

```sh
python marketplace/templates/gallery.py -o artifacts/library.html artifacts/baseline artifacts/good artifacts/bad
```

Open `artifacts/library.html` in a current browser. Each card links to its HTML report and the other five formats. Switch between English and Chinese or start with `--lang zh`. The page uses local links and embedded styling, with no JavaScript, tracking or model requests. A report passes the combined gate only when every agent passes its own gate. Pass rates for unrelated suites are kept separate.

The output file must be new. Keep the six-file directories under its parent and move them together with the index. The template checks the saved formats against each JSON archive, rejects duplicate run IDs and leaves the source files unchanged. Run the separate report checker to reconstruct decisions, including comparison with an external baseline. Review sensitive data before sharing an archive.

![Ten measured report sets, including a negative control and a before-and-after comparison on a local model](images/report-library.png)

## Explore a folder of exports in Studio

Use [the review tool](../scripts/review_reports.py) with one six-file directory or a parent folder containing several complete export directories. Keep external baseline reports in the same collection. Use only trusted exports. The verifier checks internal consistency and cannot authenticate a file's origin.

From the checkout or extracted handoff directory, check the saved files without starting the UI. Use a Python environment with EvalSpindle installed. For the second command install the web extra and build Studio or install a wheel that includes its assets. Run the script by path so the source directory does not shadow the installed UI.

```sh
evalspindle review artifacts/sample-reports --check
evalspindle review artifacts/sample-reports
```

The handoff includes `artifacts/sample-reports`. In a Git checkout, use your own output directory instead. For example, after running the commands above for `artifacts/baseline`, `artifacts/good` and `artifacts/bad`, put those three complete sets in one folder and pass that folder as the argument.

Open [Studio](http://127.0.0.1:8765) and select **Compare**. For the supplied examples, choose the two `Local tool prompts` runs, earlier execution on the left and later on the right. Select `direct` on both sides. Expand **Configuration changes** to see the protocol version. Open a task trace, select **Restart replay**, then step through the requests and the final answer. The second request in the current run has no remaining tool calls.

The review process creates a fresh in-memory database. Reading a report never imports a plugin or re-executes a saved plan. The session can run new local demos. Provider, command and Python integrations stay disabled. The original files and the default workspace are untouched. Per-run exposure comes from the archive and is separate from the session's empty spending ledger. Individual past ledger transactions and incomplete work cannot be recovered from an export. Export new local runs before stopping with Ctrl+C. Use `--port 8766` if the default port is occupied.

## What gets compared

A run signature covers the normalized plan, engine version, turn protocol, effective prices and registered extension versions. A task fingerprint covers its entire normalized definition. Pairing requires the same task ID and fingerprint. Changes to limits, text, references or scoring rules create exclusions even if the visible version label did not change.

For each matched task, compute its pass fraction across repeats. The paired rate is the mean of these fractions. A decline is any negative change, including a single failed repeat. Cost and time use the mean per trial within each task before the equal-weight aggregation. Growth is the change divided by the baseline. A positive cost after a zero baseline generates a warning. Relative growth is undefined for a zero denominator. Missing cost leaves total and mean null. Known partial spend and unsettled reservations remain separate.

A single run with multiple agents uses the first listed as its internal control. A trusted external baseline can also be supplied. The engine checks the planned trial count, task hashes, versions, agents and unique trial positions before dispatch. It pins the normalized baseline archive digest and agent selection for resume. These checks catch missing or inconsistent evidence. A digest alone cannot establish who created the archive. The external decision takes priority, and the comparison is stored at completion. An archived report can be read independently of the prior workspace. Configuration changes list labels and digests for prompts, models, code versions and registered tools. They do not isolate a causal effect. Change one variable at a time and repeat enough trials for the decision at hand.

## Reproduce a finding

1. Save the suite, trusted config without keys, lockfiles, code revision, plugin versions and model snapshot ID. Pin local model weights separately. A mutable provider alias can change.
2. Keep the complete JSON archive. It records UTC timestamps, public configuration, environment versions, task hashes, prices and observable result data. Local command arguments are omitted. Store the original argv in the reviewed plan.
3. Re-export the JSON with the same EvalSpindle version. Check that rendered bytes match before comparing a fresh run. The CLI normalizes output to UTF-8. Timing, IDs and provider responses can differ on re-execution.
4. For replay, select the recorded trial and inspect public events in sequence. Replay reads saved observations, even if the original adapter is no longer installed. The SDK and API reconstruct the weighted score using the original plan and the saved repeats for that exact run, agent and task. Agreement can change while repeats are still being collected. For a completed run, the returned trial includes the same agreement and score as the archived result.
5. For a new execution, recheck consent and budgets, record the new ID and compare matched tasks. Verify that disagreements remain when rerun. No significance test is implied.

The duration summary sums per-trial times. It may exceed wall-clock time under concurrency. P95 uses the nearest-rank observation. The histogram bins cover fractional scores in steps of 0.2, with 1 included in the final bin. [Scoring details](scorers.md) explain why high stability, a good subjective verdict and a passing objective result are different measurements.
