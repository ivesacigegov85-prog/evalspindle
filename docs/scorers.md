# Scoring and custom graders

## Objective rules

Checks produce a label, kind, dimension, required flag, weight, pass flag and concise evidence. A missing selector fails the check. JSON Pointer escapes a slash as `~1` and a tilde as `~0`. Array indices are zero-based.

| Kind | Behavior |
| --- | --- |
| `equals` | Compare the output or `path` against `value`. A missing or null value uses the corresponding task reference. Object order is ignored. Array order matters. |
| `contains`, `not_contains` | Case-sensitive substring, array membership or object-key presence |
| `range` | Inclusive `minimum` or `maximum` over a numeric value. Booleans are excluded. |
| `length` | Check the length of the selected value against inclusive bounds |
| `schema` | Validate the selected value against the bounded JSON Schema Draft 2020-12 object in `value`. Pattern and reference keywords are disabled. |
| `file`, `absent` | Compare complete virtual file text or verify a path no longer exists |
| `state` | Compare simulated state at a JSON Pointer to an explicit value |
| `tool_order` | Exact sequence of requested, accepted tool names, including repeats |
| `tool_args` | Require at least one call to the tool named by `path` with exactly matching arguments |
| `unit` | Evaluate a numeric expression or one-return `solve` function against a list of cases with named `args` and `expected` |
| `plugin` | Dispatch the explicitly registered grader named in `path` |

The unit interpreter accepts numeric literals, named numeric variables, unary signs, `+`, `-`, `*`, `/`, `//`, `%`, `abs`, `min`, `max` and bounded `round`. It limits source length, AST size and magnitudes. Function parameters bind by name. Imports, loops, attribute lookup and arbitrary Python execution are outside this language. See the [implementation cases](../evalspindle/benchmarks/tasks/11-code.yaml) and [repair cases](../evalspindle/benchmarks/tasks/12-repair.yaml).

## Read the numbers

A trial passes when execution finishes within policy, every required check passes, and the sum of passed rule weights divided by all rule weights reaches `task.min_score`. An optional check still contributes to the weighted fraction. For a required check of weight 3 and an optional check of weight 1, passing only the first yields 0.75. Set `min_score` appropriately.

The diagnostic score is separate from the pass decision. Each dimension has default weight 1. `Plan.weights` overrides individual weights. Compute a weighted mean over available dimensions. A zero denominator yields zero. Rules explicitly tagged `correctness`, `adherence` or `tools` replace the corresponding fallback with the weighted fraction of checks for that dimension. A policy block forces those explicit fractions to zero.

| Dimension | Fallback measurement |
| --- | --- |
| Completion | One for objective pass, zero otherwise |
| Correctness | Fraction of all passed rule weights |
| Adherence | One unless policy blocked execution. Add instruction assertions for stronger evidence. |
| Tools | Policy compliance when tools were allowed or used. Unavailable otherwise. Add tool order and argument checks for precision. |
| Efficiency | Maximum of zero and one minus elapsed seconds divided by the timeout |
| Cost | Maximum of zero and one minus estimated spend divided by the trial budget. Zero spend with a zero cap scores one. Unknown cost stays unavailable. |
| Stability | Frequency of the modal combination of terminal status, redacted output and final simulated state hash over matched repeats. Unavailable for one trial. |

Aggregate stability averages the available agent-task groups. A consistently wrong answer can be stable. Efficiency is machine-dependent. The primary release signal is the objective success rate. Time and cost limits are independent of score weights.

## Add an in-process grader

```python
from evalspindle import Engine, Plan, Registry, Rule, Store, Suite, Task

def same_set(output, rule, workspace):
    expected = workspace.task.expected
    ok = isinstance(output, list) and sorted(output) == sorted(expected)
    return ok, "Compare values with multiplicity, ignoring order"

registry = Registry()
registry.grader("same-values", same_set, version="1")
task = Task(
    id="labels", name="Copy labels", description="Return all labels.",
    input={"value": ["lime", "fig"]}, expected=["fig", "lime"],
    rules=[Rule(kind="plugin", path="same-values")],
)
with Store(":memory:") as store:
    result = Engine(store, registry).run(Plan(suite=Suite(name="Labels", tasks=[task])))
    assert result.summary["passed"] == 1
```

A grader sees the reference and completed workspace. Keep it deterministic and side-effect free. Do not mutate the task or send data to an external service. Version changes belong in the manifest. The [fruit extension](../examples/extension/fruit_plugin/__init__.py) shows packaging, registration and a non-built-in tool.

## Optional model judging

An optional `Plan.judge` is a model configuration subject to the same quote. It receives the task description, input, answer and reference. Return a final JSON object with `score` between zero and one and a short public `verdict`. The verdict is stored under `result.judge` with `source="llm"`. Judge failure produces a missing grade and error, never an automatic pass. Model scores do not override objective assertions. The judge shares call, time, usage and spend limits. A shared timeout can still terminate the trial. Treat model grading as fallible and potentially sensitive.
