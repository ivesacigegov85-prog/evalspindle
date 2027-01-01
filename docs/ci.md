# Agent quality checks in GitHub Actions

[Verify](../.github/workflows/ci.yml) runs the local pack on pull requests, pushes to main and manual dispatch. It requires no model credentials. It includes Python across Windows, macOS and Linux, PostgreSQL, packaging, a browser workflow and a Compose persistence check. The job named **Agent quality gate** exits nonzero on a policy violation. A maintainer must configure that status as required in repository rules to actually block a merge.

## Exercise the policy locally

```sh
evalspindle run core --quiet -o artifacts/baseline
evalspindle run core -a reference --baseline artifacts/baseline/report.json --min-success 0.90 --max-drop 0 --max-cost-growth 0.30 -o artifacts/good
evalspindle run core -a quick --baseline artifacts/baseline/report.json --min-success 0.90 --max-drop 0 --max-cost-growth 0.30 -o artifacts/bad
```

The last command should exit 1. Quick passes 31 of 36 and drops five cases. Inspect `artifacts/bad/report.html`. A mean-cost increase greater than 30% is a warning by default. Add `--fail-on-warning` for strict budgets and `--require-cost` when missing usage must fail. Missing comparisons cannot establish improvement.

## Integrate with an existing project

After installing EvalSpindle from a reviewed revision or wheel, adapt these steps to your own versioned baseline and candidate. Preserve the quality command's exit code.

```yaml
permissions:
  contents: read
steps:
  - name: Evaluate the candidate
    run: >-
      evalspindle run -c tests/candidate.yaml
      --baseline tests/baseline.json
      --min-success 0.90 --max-cost-growth 0.30 --max-drop 0
      --github-summary -o artifacts/agent
  - name: Keep review evidence on failure
    if: always()
    uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
    with:
      name: agent-evidence
      path: artifacts/agent/
      retention-days: 7
```

The included workflow deliberately exercises the reference as both baseline and candidate to validate the framework. Replace them with a reviewed baseline and your candidate to evaluate your product. Obtain historical baselines from a trusted build, pin the task revision and compare the same tool privileges. An untrusted pull request must not be able to replace both sides of a release decision.

## Recheck a candidate offline

With the baseline and candidate exports available locally, retain the decision even when a gate blocks.

```sh
evalspindle verify artifacts/change --baseline artifacts/base/report.json
evalspindle analyze artifacts/base/report.json artifacts/change/report.json --min-success 0.90 --max-cost-growth 0.30 --max-drop 0 --format json --output artifacts/review.json --enforce
```

The success floor and per-task decline limit block. A cost increase above 30% is a warning unless promoted with `--fail-on-warning`. Use `--require-cost` when incomplete billing must block. The [decision policy](analysis.md) also calls for review when definitions disappear or change. Select new output paths for subsequent builds. The [team pilot](pilot.md) includes a local passing control and a deliberately blocked one.

Do not run arbitrary external agents, plugins or untrusted repository code with secrets. Do not auto-approve network quotes. Hosted CI minutes, storage and model charges are separate costs. The workflow uses [pinned actions and restricted permissions](https://docs.github.com/en/actions/reference/security/secure-use). A [skipped workflow](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/skipping-workflow-runs) provides no validation and may leave a required status pending.

## Catch intermittent failures

Run the success gate on repeated trials first. Check the same JSON in a subsequent step with `evalspindle stability artifacts/core/report.json --min-repeats 3 --max-flaky 0 --enforce`. Use `--repeats 3` on the original run. This adds no inference calls. A review or block fails the step. Read the [policy reference](stability.md) before requiring identical output.
