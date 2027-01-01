# Repeatability · BLOCK

Run `1f573494e3a44535ac0a359fb8195e7b` · 6 agent/task pairs · 2 repeats per pair

Mixed verdicts **1** · Never passed **0** · Always passed **5** · Single observations **0**

Require at least 2 repeats, at most 0 mixed pairs and at least 0.0% agreement (0 below threshold).

| Agent | Task | Passed | Verdict | Agreement | First pass | First non-pass | First change vs #1 |
|---|---|---:|---|---:|---:|---:|---:|
| `examples` | `remaining-ribbons` | 1/2 | flaky | 50.0% | 1 | 2 | 2 |
| `direct` | `crate-label` | 2/2 | always passed | 100.0% | 1 | — | — |
| `direct` | `remaining-ribbons` | 2/2 | always passed | 100.0% | 1 | — | — |
| `examples` | `crate-label` | 2/2 | always passed | 100.0% | 1 | — | — |
| `two-turn` | `crate-label` | 2/2 | always passed | 100.0% | 1 | — | — |
| `two-turn` | `remaining-ribbons` | 2/2 | always passed | 100.0% | 1 | — | — |

Agreement is the share of the most frequent outcome (status, visible output and final state). A repeatable error can reach 100%. Check task success separately.

The last three columns are trial numbers. Inspect those trials in Studio or use `evalspindle replay` against the original database.
