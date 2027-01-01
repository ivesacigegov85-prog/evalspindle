# Good first issue candidates

These are contribution proposals. No issues have been opened automatically. Check for existing work before starting. Each change should include a small test or a reproducible documentation check.

| Candidate | Starting point | Done when |
| --- | --- | --- |
| Add a synthetic quality-control dataset | [Label examples](../marketplace/datasets/labels.json) | Four new original examples include an empty list, duplicates, Unicode and a negative control. The catalog validator passes. |
| Add an accessible copy action for a run ID | [Studio results](../web/src/Results.tsx) | Keyboard users can copy or select the ID. Both languages announce success and clipboard denial. Add a Playwright case. |
| Document common task authoring errors | [Authoring guide](authoring.md) | Show an invalid identifier, an unsafe path and a missing tool. Include the corrected version and verify errors against the current parser. |
| Add a report template for flaky cases | [Triage example](../marketplace/templates/triage.py) | Use an exported JSON report, group by task and agent, and distinguish a consistently failing task from a mixed outcome. Include a single-repeat case. |
| Add a daylight-saving boundary example | [Task files](../evalspindle/benchmarks/tasks) | Use explicit offsets and an original synthetic calendar. Put the new example in the marketplace to keep Core 36 stable. Include a wrong-offset test. |
| Improve chart keyboard access | [Studio source](../web/src) | Pick one chart. Make the same values available with keyboard and touch, without depending on color. Test a missing cost. |
| Add a literal Unicode round trip | [Tests](../tests) | Exercise combined characters, right-to-left text and an emoji in a synthetic task. Verify JSON reimport, HTML escaping and CSV safety. |

Read [Contributing](../CONTRIBUTING.md) and [the conduct policy](../CODE_OF_CONDUCT.md) before posting. Keep shared recordings, logs and test inputs synthetic.
