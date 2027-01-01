# A small team pilot

Use one release decision from a real project to evaluate the workflow. Start with offline agents and synthetic inputs. Reserve two short sessions, one to establish the baseline and another to review the candidate. Define the decision and stop conditions before looking at the candidate.

## Assign responsibility

| Owner | Deliverable |
| --- | --- |
| Application maintainer | One versioned task pack, a pinned agent revision, the production prompt hash and the tool permissions it needs |
| Reviewer | Independent expectations and at least one deliberately bad output per important capability |
| Operator | A restricted local workspace, spend policy, backup and verified restore target |
| Release owner | Written thresholds, baseline provenance, exception decisions and a final ship, hold or investigate decision |

These can be roles on a small team. Keep the reviewer independent of any edit to the expected results. Use the local API only on a trusted machine. Exchange reviewed artifacts through your team's existing access-controlled storage. Studio has no remote user authentication.

## Session 1 · Establish controls

1. Pick a narrow workflow, for example normalizing issue tags. Include ordinary inputs, a boundary value, a malformed item and an impermissible action. Replace real identities with synthetic data. Express the expected result independently of the implementation.
2. Choose a baseline that previously met the acceptance criteria. Pin task hashes, model and prompt revisions, tool versions, prices, repeat count and limits. Keep a separate copy of the original six files and record its provenance.
3. Run the local controls below in a clean directory after [installation](quickstart.md). Execute commands individually so the expected nonzero status does not stop the exercise. The first and second jobs should pass. The third should return 1 and still write its evidence.

```sh
evalspindle run core --repeats 2 --quiet -o artifacts/base
evalspindle run core --repeats 2 --quiet --baseline artifacts/base/report.json --max-drop 0 -o artifacts/control
evalspindle run core -a quick --repeats 2 --quiet --baseline artifacts/base/report.json --max-drop 0 -o artifacts/change
evalspindle review artifacts --check
```

4. Apply the same thresholds separately. The positive control should return 0 and the negative control should return 1. Save both decisions.

```sh
evalspindle analyze artifacts/base/report.json artifacts/control/report.json --max-drop 0 --max-cost-growth 0.30 --enforce --output control.md
evalspindle analyze artifacts/base/report.json artifacts/change/report.json --max-drop 0 --max-cost-growth 0.30 --monthly-trials 2500 --monthly-cap-usd 0 --enforce --output change.md
```

The default 90% success floor and a zero allowed drop protect different things. A 30% cost increase threshold raises a warning when growth can be measured. Zero-cost controls do not exercise positive billing. The [budget tests](../tests) use synthetic usage and prices. For stricter policy, decide in advance whether to require complete pricing and promote warnings.

## Session 2 · Review one change

Use the same plan for both runs, varying only the revision you intend to test. With stochastic agents, repeat more than once, retain all attempts and examine failures across repeats. If you need a provider, follow the [consent process](pricing.md) before each dispatch. Start with a small cap and explicit stop authority. Never retain credentials in task files or reports.

Run `evalspindle review artifacts` to inspect the local example. For your own project, choose a separate folder. Record exclusions, inspect the first changed action in each critical failure and check the final state, including files and tool side effects. An interval describes sensitivity to task selection. It does not prove that the change caused a result.

| Condition | Immediate action |
| --- | --- |
| Evidence mismatch, suspected secret, forbidden side effect or unexpected dispatch | Stop the pilot. Restrict the evidence, follow [security guidance](../SECURITY.md) and investigate before another run. |
| Missing original tasks, changed definitions, missing prices with a cap or unsettled holds | Hold the release. Resolve coverage and billing with the operator. A replay cannot settle a charge. |
| Interrupted execution | Confirm that the worker has stopped. Inspect the lease and holds, then follow [resume instructions](cli.md#execution-controls). |
| Gate failure or critical regression | Preserve the failing run and the last passing version. Fix one cause, increment its revision, rerun and attach the new decision. |
| All checks pass | Review task representativeness and the untested paths before signing off. Rehearse restoring an isolated copy with the [deployment guide](deployment.md). |

## Decision worksheet

Copy this table for each revision. The example column comes from the [recorded local matrix](evidence/walkthrough.md). Monthly volume and the cap are hypothetical inputs. Supply your own observations in the last column.

| Item | Example | Your project |
| --- | --- | --- |
| Decision and owner | Compare Reference against Quick, maintainer demo | |
| Definition coverage | 36/36 matched, 2 repeats per agent | |
| Observed passes | 72/72 → 62/72 | |
| Loss and agreement | 5 tasks regressed, both agents had 100% outcome agreement | |
| First evidence | `tag-scan`, repeat 1, output event 5 on both sides | |
| Cost basis | Local API fees USD 0. Host costs unmeasured. | |
| Planned workload and API cap | 2,500 trials/month, USD 0 | |
| Operator minutes to reproduce and investigate | Unmeasured | |
| False alarms after human review | Unmeasured | |
| Decision and remaining risks | Block Quick. The test set is synthetic. | |

Measure staff time, false alarms and known regressions caught on your own cases. Compare with your existing review process under the same conditions. Continue only if the findings justify the cost of maintaining the tasks. Record a reason to stop as carefully as a reason to proceed.
