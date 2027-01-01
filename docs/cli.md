# CLI reference

`evalspindle` and `python -m evalspindle` expose the same Typer application. Use `--help` after a subcommand to list flags. Global `--db` goes before the command. The precedence is command option, `EVALSPINDLE_DB`, then `.evalspindle/studio.sqlite3` relative to the working directory. Keep the database outside version control.

| Operation | Example |
| --- | --- |
| Show version | `evalspindle --version` |
| Check local capabilities | `evalspindle doctor --json` |
| Require the optional server and compiled assets | `evalspindle doctor --studio` |
| Create a local Python agent and three tests | `evalspindle init agent-check` |
| List local packs | `evalspindle benchmarks` |
| Materialize a built-in definition | `evalspindle validate core -o artifacts/core.yaml` |
| Validate one file | `evalspindle validate examples/meter.json` |
| Run a single task | `evalspindle run meter-total` |
| Filter a pack | `evalspindle run core --task tag-scan --task meter-total` |
| Compare all three local profiles | `evalspindle run core -a reference -a quick -a legacy --repeats 2 --min-success 0` |
| Load a trusted plan | `evalspindle run -c examples/prompts.yaml -o artifacts/prompts` |
| Check a network quote | `evalspindle run -c examples/providers.yaml --quote` |
| View recent IDs | `evalspindle history --limit 20` |
| Read an event log | `evalspindle replay RUN_ID tag-scan --agent quick --trial 1` |
| [Check repeatability](stability.md) | `evalspindle stability RUN_ID --min-repeats 3 --max-flaky 0 --enforce` |
| Rebuild reports | `evalspindle export RUN_ID -o artifacts/copy -f html -f json` |
| Compare archived runs | `evalspindle compare BEFORE.json AFTER.json --base reference --candidate quick --max-drop 0` |
| Recheck six files and the original gate | `evalspindle verify artifacts/change --baseline artifacts/base/report.json` |
| Check multiple related exports together | `evalspindle review artifacts --check` |
| Inspect archived runs on loopback | `evalspindle review artifacts --port 8766` |
| Save a new policy decision | `evalspindle analyze BEFORE.json AFTER.json --format json --output decision.json --enforce` |
| Bounded local schedule | `evalspindle schedule --suite starter --agent reference --every 3600 --count 3` |
| Serve local UI and API | `evalspindle studio --demo --port 8765` |

Replace uppercase IDs and paths with actual values. Bare `run` selects Starter 10, Reference, one repeat, concurrency four, zero retries. A suite can be a built-in pack, task ID, or file. A trusted `--config` may contain a plan whose `suite` is an inline suite or a file relative to the config. Explicit CLI options override the config. Repeated `--agent` replaces the config agent list. Use named entries in a plan for two variants of the same provider.

## First use and offline review

`doctor` checks Starter, SQLite and local dependency availability without looking up accounts, sending requests or loading third-party plugins. Missing optional packages only matter when explicitly required. Use `init` in a trusted parent directory. It defaults to a new `agent-check` folder and refuses an existing destination. Follow its README to turn an intentional boundary failure into a pass.

`verify` reads a complete export directory. Supply the original baseline JSON for a run that depended on one. A consistent set can describe a failed gate. A mismatch or unreadable archive exits 1. To inspect multiple trusted sets together, put them in separate subdirectories of one folder, including their baselines. `review FOLDER --check` verifies them in memory. Without `--check`, it opens a [temporary workspace](reports.md#explore-a-folder-of-exports-in-studio) using the Studio extra and assets. The checkout script remains available.

`analyze` accepts two report paths or stored IDs. For a single matrix use the ID twice and set `--base` and `--candidate`. Set `--monthly-trials` and optionally `--monthly-cap-usd` to project cost. The [decision guide](analysis.md) explains missing prices, task continuity, the sensitivity interval and how this policy differs from the recorded one. The default output is Markdown. An output file must be new. `--enforce` writes the decision first and returns 1 for either a block or a review.

## Execution controls

- `--repeats` multiplies cells, `--concurrency` bounds simultaneous trials, `--retries` retries eligible execution errors in a fresh workspace. Failed assertions, timeouts, policy blocks and unresolved charges do not trigger an automatic retry.
- `--timeout` is seconds per trial. `--max-calls` includes model and judge turns. `--max-tools` bounds mediated tool dispatch. `--max-tokens` bounds measured cumulative input and output.
- `--task-budget` applies per trial. `--run-budget` and `--daily-budget` limit metered USD across the run and workspace UTC day. Review [budget semantics](pricing.md).
- `--label` sets a human-readable run name. `--quiet` suppresses per-trial stderr messages. `--plugin NAME` loads one trusted installed extension and is repeatable.
- `--resume RUN_ID` requires the identical original configuration, including limits, plugin versions and the original external baseline report and agent pairing. Repeat the original command with that flag after a pause or interrupted lease. Review a network quote again.
- `--quote` validates and prints the estimate, then exits. `--approve` takes the reviewed fingerprint prefix. Do not authorize by piping the output into another command.
- `-o DIR` writes all six report formats. `--github-summary` appends the compact report to `GITHUB_STEP_SUMMARY`. `export` reads a database ID or `report.json`. Allowed `--format` values are `html`, `json`, `csv`, `markdown`, `junit` and `github`.

After an unexpected worker exit, verify it has actually stopped. The workspace reports a stale run as paused once 45 seconds have elapsed since the last heartbeat. A shared hold or a settled charge for an unfinished remote trial requires review before any new dispatch. To practice locally, run `python scripts/check_recovery.py` from a checkout with EvalSpindle installed. The [recovery demonstration](../scripts/check_recovery.py) only interrupts its own child in a temporary SQLite workspace. It waits for the real lease, resumes from the installed CLI and checks all 216 trial replays and six exports. It takes at least 45 seconds.

## Quality policy

`--min-success` defaults to 0.90 **per agent**. `--max-cost-growth` defaults to 0.30. Set `--max-time-growth` or `--max-drop` to check additional changes. Rate and growth arguments are fractions. `--max-drop 0` blocks any decline on a matched task. `--fail-on-warning` promotes warnings to failures. `--require-cost` rejects incomplete totals. `--baseline` accepts a completed ID or JSON path. Use `--baseline-agent` to select a specific control. An internal matrix uses the first agent as the control when no external baseline is supplied.

Exit code **0** means the command succeeded and any checked gates passed. **1** indicates a failed quality gate or incomplete run. **2** indicates invalid input or a refused operation. Runtime faults can still yield a stored error trial. Inspect the report.

The scheduler runs the first local demo immediately, then waits against a monotonic target. It runs at most 10,000 iterations in the foreground. It never installs a background service or forwards network approval. Use a conventional CI scheduler with your own consent policy for other workloads.
