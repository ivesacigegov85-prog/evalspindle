# Deciding whether to ship an agent change

Use the same task definitions on both sides. A pass on easier tasks says little about a regression on the old workload. Keep your examples, prompts, tool versions and price assumptions in version control.

## Reproduce a loss

From a checkout with EvalSpindle installed, run these commands individually. The second command should exit 1. Its evidence is still written.

```sh
evalspindle run core --repeats 2 --quiet -o artifacts/base
evalspindle run core -a quick --repeats 2 --quiet --baseline artifacts/base/report.json --max-drop 0 -o artifacts/change
evalspindle verify artifacts/change --baseline artifacts/base/report.json
evalspindle analyze artifacts/base/report.json artifacts/change/report.json --max-drop 0
```

The two local programs have a deliberate difference on five of 36 tasks. Quick loses 13.89 percentage points on this synthetic workload. The number describes these examples only. Use the run IDs instead of filenames when both sides are in your workspace. For a single matrix, pass its ID twice and select different agents with `--base reference --candidate quick`.

The **verify** command checks whether the six files agree. It can succeed when the recorded gate failed. **analyze** calculates a new policy decision. Reapply your intended thresholds. It does not inherit a policy from either file. Use the hash and source of the original reports to establish provenance separately.

## Add a workload

```sh
evalspindle analyze artifacts/base/report.json artifacts/change/report.json --monthly-trials 12000 --monthly-cap-usd 40 --format json --output artifacts/decision.json --enforce
```

This example uses a hypothetical 12,000 trials a month and a USD 40 cap. The offline programs have zero API fees. The candidate still fails the default 90% success threshold. With `--enforce`, both a block and a review exit 1. The file is written first. A configuration error exits 2. Output paths must be new files.

| Decision | Meaning |
| --- | --- |
| Block | The comparison gate fails or the candidate's projected spend exceeds the cap. A comparison with zero matched tasks also blocks. |
| Review | The same agent and run were chosen twice, earlier tasks are missing or changed, candidate spend is unsettled, or a cap was set without sufficient cost data. |
| Pass | The selected checks passed. Inspect warnings, effect size and scope before release. |

Adding tasks cannot conceal removed or changed baseline tasks in the default brief. For a deliberate suite revision, examine the exclusions first. Only then consider `--no-require-continuity`. Ordinary `compare` follows its existing gate. Its definition-change warnings can be promoted with `--fail-on-warning`. The comparison gate evaluates the whole candidate. The interval, cost tradeoff and scenario use only the paired subset. Neither command authorizes model calls.

## Locate a change

See the [local CPU example](local-models.md#one-extra-field-changed-the-result) where an extra JSON key changed how a response was interpreted. Its [decision file](evidence/rc2-contrast.md) names the two repeat numbers and events without including either payload.

In **Regression detector**, filter to **Regressions** and open **First difference**. For each declining task the comparison selects the earliest passing baseline repeat and earliest failing candidate repeat. They can have different repeat numbers. The failed rule kinds summarize all candidate repeats. The two trace buttons open the exact events on the corresponding recordings.

The comparison walks public actions in order. It compares the kind and canonical payload of outputs, tool requests and results, file and state changes, blocks, errors, timeouts and checks. The first mismatch, including an extra event on one side, produces pointers. Inputs, timing, usage, judge scores and administrative events are outside this comparison. Identical observed actions can therefore return no difference. A mismatch identifies a place to investigate. It cannot explain why a model behaved differently. Check other repeats, prompts, tool versions and sampling settings too.

## Read the statistics

- Pair by ID and definition hash. Divide matched count by the number of distinct baseline tasks to get coverage. Never include new, removed or changed tasks in paired deltas.
- For each side and task, divide passed trials by all planned repeats. Errors, timeouts and blocked trials stay in the denominator. Each task has one vote even if the number of repeats differs across runs.
- Subtract the baseline task rate from the candidate task rate. Report the mean change in percentage points. Count positive, zero and negative deltas separately. Each loss identifies its earliest failed candidate repeat and the failed rule kinds across repeats.
- Agreement uses the frequency of the most common observable outcome hash for each repeated task, averaged over eligible tasks. An agent that always makes the same mistake can have perfect agreement. Single repeats have no agreement statistic.
- From eight matched tasks onward, draw 4,096 samples of the same size, each with replacement from the list of paired deltas in task ID order. Use a private Python random generator seeded with 20270101 and the lower and upper order statistics at zero-based indices 102 and 3993. The middle 95% range describes sensitivity to the **observed task mix**. The eight-task cutoff is a display choice, not a sample-size guarantee.
- The interval conditions on these measured repeats. It does not capture future output variation, task dependencies, selection bias, provider drift or run-to-run latency. Identical deltas can collapse the interval to a point even for a poor benchmark. Do not treat it as a significance test, causal attribution or service-level guarantee. None of the pass criteria depends on the interval.
- A side dominates when it has equal or better success at equal or lower cost and is strictly better on at least one measure. Different directions for quality and affordability indicate a tradeoff. Unknown spend prevents a dominance claim.

## Project spend without calling a provider

Multiply each side's paired mean cost by the hypothetical number of **trials**, including failures. A task run three times against one model contributes three trials. The calculation uses the recorded decimal amounts and an inclusive cap. Unpriced paired trials or unsettled holds preclude a forecast for that side. Unknown values appear as `null` in JSON and a dash in Studio. Assumptions include an unchanged task mix, token usage, retries, judge configuration and rates. See [pricing](pricing.md) for source dates, caveats and limitations. Review your own price card before relying on this scenario.

## Use Python or Studio

```python
from evalspindle import AgentSpec, Engine, Gate, Plan, Scenario, Store, analyze, builtin

with Store(":memory:") as store:
    matrix = Engine(store).run(Plan(
        suite=builtin("core"),
        agents=[AgentSpec.local("reference"), AgentSpec.local("quick")],
        repeats=2,
    ))
    decision = analyze(
        matrix, matrix, "reference", "quick",
        gate=Gate(max_drop=0),
        scenario=Scenario(monthly_trials=12000, monthly_cap_usd=40),
    )
    assert decision.matched == 36
    assert len(decision.regressions) == 5
    assert decision.decision == "block"
    print(decision.model_dump_json(indent=2))
```

In **Compare**, choose a run and agent on each side. Read **Decision brief**, expand **Monthly cost scenario**, enter a workload and select **Calculate**. Use **Download brief** or **JSON** for the same calculation. The trace-free download includes IDs and rule kinds. It omits conversation text, screenshots, arbitrary check labels and model responses. Inspect identifiers before sharing. For the underlying event data select a row in **Regression detector**. The browser never substitutes a re-execution for replay.
