# Five-minute quickstart

[简体中文](quickstart.zh-CN.md)

Use a local checkout. Allow additional time to download dependencies on a cold machine. No model, API key, Node installation or database service is needed for this path.

## 1. Install the Python core

Use Python 3.11 or newer. In the project directory, create a new virtual environment.

```sh
python -m venv .venv
```

On macOS or Linux you may need `python3`. Activate the environment with `source .venv/bin/activate` in bash or zsh. In Windows PowerShell use `.\.venv\Scripts\Activate.ps1`. If your shell prevents activation, use `.\.venv\Scripts\python.exe` in place of `python` and `.\.venv\Scripts\evalspindle.exe` for the CLI.

```sh
python -m pip install .
evalspindle --version
evalspindle doctor
evalspindle benchmarks
```

For a lockfile-based development environment you can use `uv sync --frozen --extra web --extra postgres` and prefix CLI commands with `uv run --no-sync`. See [deployment](deployment.md) for the optional Agents SDK, platform notes, a bundled web wheel or Docker. The [report guide](reports.md) includes a local consistency check for the exported files.

## 2. Verify a complete pass

```sh
evalspindle run starter --min-success 1 -o artifacts/first
```

Reference should pass all ten trials. Check `artifacts/first/report.html` in a browser. Each trial has objective assertions and an expandable event log. The local program incurs no API fees. Its unreported token counts display as N/A.

## 3. Expose a regression

```sh
evalspindle run extraction --quiet -o artifacts/base
evalspindle run extraction -a quick --baseline artifacts/base/report.json --max-drop 0 -o artifacts/new
```

The second command should exit with code **1**. Quick keeps case variants of the same issue tag. The report shows a decline on `tag-scan`. A known failure makes the release check testable. Both reports are saved even when the gate fails.

```sh
evalspindle verify artifacts/new --baseline artifacts/base/report.json
evalspindle analyze artifacts/base/report.json artifacts/new/report.json --max-drop 0
```

The verifier should succeed. It reproduces the recorded failure. The second command should print **BLOCK**. Add `--enforce` when a blocked decision should fail your build. See [the decision guide](analysis.md).

## 4. Inspect evidence and change the prompt

```sh
evalspindle history
evalspindle run -c examples/prompts.yaml -o artifacts/prompts
evalspindle export artifacts/prompts/report.json -f markdown -o artifacts/rebuilt
```

For the paused or completed run ID printed by `history`, use `evalspindle replay RUN_ID tag-scan --agent quick`. The prompt example uses explicit case-handling instructions supported by the local Quick program. The original version and the normalized version run three times each. The example gate allows the intentionally weak baseline.

## 5. Bring your own test

For a local Python agent, run `evalspindle init agent-check` from the project root. Open the generated README and work inside that new directory. Change the comparison in the agent, advance its revision and rerun the same suite. The boundary case should move from failed to passed. See [the end-to-end example](../README.md#fix-your-own-agent).

Copy [the sum example](../examples/total.yaml), change one batch size, and run `evalspindle run path/to/your.yaml`. The reference assertion should fail until the independently checked total is updated. Use [the authoring guide](authoring.md) to add a tool or a JSON Schema check. To compare a real agent, follow [the adapter guide](adapters.md) and review its quote first.
