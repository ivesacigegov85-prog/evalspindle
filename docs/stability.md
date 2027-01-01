# Investigate intermittent failures

One green trial cannot establish repeatability. Run the **same task definition** several times against the same agent, then compare the recorded outcomes. EvalSpindle can do this without another model call.

## Reproduce a failure locally

From a source checkout with the Python package installed, run the following commands separately.

```sh
python -m examples.repeats
evalspindle stability artifacts/repeats/report.json --enforce
```

The [counter](../examples/repeats.py) sums three accepted batches. Trial 2 deliberately drops the last batch. The report records **3/4 passes**, **75% agreement**, first pass **#1** and first non-pass **#2**. The enforced command exits **1**. The example prints a replay command containing its actual run ID. Run it from the same directory with the same database to see the observed answer of 31 where the expected total was 42.

With a bundled Studio installation, open **Runs → Dropped batch → Repeatability**. Filter to **Mixed verdicts** and open either trial number. Choosing a trial reads the existing timeline. **All repeats · JSON** downloads the complete diagnosis, including pairs outside the selected filter. A standalone Docker deployment uses its own database. Use [archive review](reports.md#explore-a-folder-of-exports-in-studio) to inspect a host directory.

## Read the result

The input must be a completed run with the planned agent × task × repeat matrix intact. The CLI checks a supplied JSON archive against its recorded events, grades, usage and summary. The underlying source still has to be trusted. The command does not replay tools, load plugins, contact providers or recompute the original model judgments. Use [verify](reports.md) for cross-run decisions and all six files.

| Field | Meaning |
| --- | --- |
| `flaky` | At least one pass and one non-pass in the same pair |
| `never_passed` | At least two trials and no passes |
| `always_passed` | At least two trials and all passed |
| `insufficient` | Only one trial. Agreement is null. |
| `statuses` | Counts of each recorded status, including failed checks, blocked actions, errors and timeouts |
| `agreement` | Frequency of the most common recorded outcome divided by repeats |
| `first_different` | Earliest trial whose outcome differs from trial 1, even if both passed |

A recorded outcome combines final status, visible output and the workspace state fingerprint. It excludes elapsed time, price and token counts. Two different tool paths can produce the same outcome. Inspect the timelines when the path matters. Counts describe the observed trials only. They do not predict the probability of the next failure.

## Enforce a policy

```sh
evalspindle run core --min-success 0.90 --repeats 3 -o artifacts/core
evalspindle stability artifacts/core/report.json --min-repeats 3 --max-flaky 0 --enforce
evalspindle stability artifacts/core/report.json --agent reference --format json -o artifacts/repeats.json
```

The first command enforces correctness for each agent. The repeatability check uses **two** required repeats, **zero** allowed mixed pairs and **no** minimum agreement by default. Set `--min-agreement 0.8` to require at least 80% for **every** pair. This can reject varied but acceptable answers, so use it only where the contract calls for consistency. The sample output path must be new. Omit `-o` to write to standard output.

1. **Block** when mixed pairs exceed `--max-flaky` or an observed agreement falls below `--min-agreement`.
2. **Review** when there is no blocking observation and fewer than `--min-repeats` trials per pair.
3. **Pass** otherwise. A consistent failure can pass this check. Keep the success gate enabled.

With `--enforce`, both block and review exit 1. Invalid evidence, invalid thresholds or an unknown agent exit 2. Without enforcement, a valid diagnosis exits 0. Pair counts apply to the selected agent or to all agents when none is specified.

## Integrate with Python or HTTP

```python
from evalspindle import Engine, Plan, RepeatPolicy, Store, builtin, diagnose_stability

with Store(":memory:") as store:
    report = Engine(store).run(Plan(suite=builtin("starter"), repeats=3))
    policy = RepeatPolicy(min_repeats=3, max_flaky=0, min_agreement=1)
    result = diagnose_stability(report, "reference", policy=policy)
    assert result.decision == "pass" and result.always_passed == 10
```

Use `GET /api/runs/{run_id}/stability?min_repeats=3&max_flaky=0` for the same JSON response. Add `agent` or `min_agreement` as needed. A single observation remains available in the SDK, CLI and HTTP API. Studio shows the additional panel only for completed runs with repeats.

## A recorded CPU example

![One mixed pair from a recorded local model comparison, with buttons for trial 1 and trial 2](images/stability.png)

In the [two-turn llama.cpp experiment](local-models.md#two-turn-tool-use-with-llamacpp), the `examples` variant passed `remaining-ribbons` on trial 1 and missed it on trial 2. Its aggregate score of 3/4 obscures which prompt and task to debug. The six-pair [diagnosis](evidence/rc3-stability.md) points directly to that transition. It was generated from the previous candidate's saved report. No new inference was needed.
