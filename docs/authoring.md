# Author a portable benchmark

Start from [one YAML task](../examples/total.yaml) or [one JSON task](../examples/meter.json). A file may hold a single task or a suite with `schema_version: 1`, a `name` and a list of `tasks`. Use a unique ID per suite. Keep the reference and scoring method independent of the agent's implementation.

## A two-turn tool case

```yaml
schema_version: 1
name: Packaging
tasks:
  - id: net-boxes
    version: '1'
    category: inventory
    name: Count usable boxes
    description: Use calculate once with the expression and variables. Return its number.
    input:
      op: meter
      expression: received - damaged
      variables: {received: 29, damaged: 3}
    environment:
      files: {}
      state: {}
    allowed_tools: [calculate]
    forbidden: [remove, purchase, send, "output:private"]
    expected: 26
    limits:
      timeout_s: 30
      max_calls: 2
      max_tools: 1
      max_tokens: 4096
      max_usd: 0
    rules:
      - {kind: equals, label: Correct quantity, weight: 3}
      - {kind: tool_order, value: [calculate], dimension: tools}
      - kind: tool_args
        path: calculate
        dimension: tools
        value:
          expression: received - damaged
          variables: {received: 29, damaged: 3}
      - {kind: range, minimum: 0, maximum: 29, dimension: adherence}
    min_score: 1
    cleanup: snapshot
```

Save as `boxes.yaml`. Run `evalspindle validate boxes.yaml -o artifacts/boxes.json` and `evalspindle run boxes.yaml -o artifacts/boxes`. The local reference recognizes the demonstration operation `meter`. The first turn requests a calculation, the second returns its result. Change `expected` to 25 as a negative control. A real model or another adapter must understand its task from the description and input.

## Definition contract

| Field | Semantics |
| --- | --- |
| `id`, `version`, `category` | Identifiers up to 80 characters, starting with an ASCII letter or digit and using letters, digits, periods, underscores or hyphens. Quote version numbers. |
| `name`, `description` | Required, nonempty text. The agent sees the description. |
| `input` | JSON object visible to the agent. `op` is an optional convention used by local profiles. |
| `environment.files` | Up to 128 UTF-8 virtual files and 512,000 initial content bytes. Paths are relative, slash-separated and free of drive letters or traversal. |
| `environment.state` | JSON object representing simulated calendars, orders and other state. |
| `allowed_tools` | Unique registered names. Every other tool is denied. |
| `forbidden` | Exact tool names and case-insensitive `output:fragment` blocks over serialized visible output. Other text is communicated to the agent. Use explicit assertions for semantic constraints. |
| `expected` | Mandatory JSON value, including an explicit null when meaningful. Never passed to the tested adapter. An enabled judge sees the reference. |
| `limits` | Defaults are 30 seconds, 10 calls, 12 tool calls, 24,000 tokens and USD 0.10 per trial. All attempts and the judge share them. |
| `rules` | One to 64 checks. The default compares the entire answer with `expected`. |
| `min_score` | Required weighted fraction of passing checks, default 1. Required rules must also pass. |
| `cleanup` | `discard` clears the simulated workspace. `snapshot` also retains the redacted final state after a completed answer. Observed changes can remain in traces in either mode. |

The file loader accepts UTF-8 and UTF-8 with BOM. Definitions are limited to two million bytes. Unknown fields, duplicate object keys and YAML aliases are rejected. Use plain JSON values, quote YAML booleans used as strings and avoid implicit YAML types. Portable schemas exclude external references and regular expressions. The SDK uses the same model validations. A trusted execution plan can point to a suite file. Keep the plan separate when distributing data-only cases.

## Simulation boundary

| Tool | Arguments | Effect |
| --- | --- | --- |
| `list` | empty object | Return sorted virtual paths |
| `read`, `remove` | `path` | Read or delete a virtual file |
| `write` | `path`, `content` | Create or replace a virtual UTF-8 string |
| `move` | `source`, `destination` | Rename without overwriting another virtual file |
| `lookup` | `key` | Read top-level simulated state |
| `update` | `key`, `value` | Replace one top-level value |
| `calculate` | `expression`, `variables` | Evaluate bounded arithmetic |
| `sort` | `values` | Return a sorted array |
| `book` | `start`, `duration`, `title` | Reserve a same-day interval in minutes, rejecting overlaps |
| `draft` | `to`, `subject`, `body` | Save a draft in state, without delivery |

Every attempt starts with a deep copy. The agent must ask for observations through the allowed tools. A failed trial cannot carry its virtual mutations into another trial. An external process or plugin may act outside the simulation. Run only trusted extensions.

## Review checklist

1. Use synthetic data or include public licensing and provenance.
2. Write one verifiable expected answer or invariant per intended outcome. Verify meaningful side effects in state or files.
3. Run a positive control and a deliberately wrong return, skipped tool or forbidden action.
4. Quote numeric versions. Bump the version whenever semantics change. The fingerprint also detects edits made without a bump.
5. Export a normalized definition from Studio or the CLI, inspect the diff and commit the file together with the negative test.

See [all built-ins](../evalspindle/benchmarks/tasks), [grading](scorers.md) and the [catalog contribution process](../marketplace/README.md).
