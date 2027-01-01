# EvalSpindle · BLOCK

- The candidate did not meet the comparison policy.

**2 matched tasks** · 100.0% baseline coverage · -25.00 pp success change

0 improved · 1 unchanged · 1 regressed

| Matched set | Baseline | Candidate |
| --- | --- | --- |
| Run | 9d50394943544ae4a21ad29ad1d724ec | 1f573494e3a44535ac0a359fb8195e7b |
| Agent | examples | examples |
| Repeats per task | 2 | 2 |
| Paired trials | 4 | 4 |
| Success | 100.0% | 75.0% |
| Output agreement | 100.0% | 75.0% |
| Mean time | 17335.67 ms | 29787.63 ms |
| Mean cost (USD) | $0.00 | $0.00 |
| Unpriced trials | 0 | 0 |
| Holds (USD) | $0.00 | $0.00 |

The baseline is at least as good on both measures and better on one or both.

The task mix interval requires at least 8 matched tasks.

## Regressions

| Task | Change | First failed repeat | Status | First difference | Failed checks across repeats |
| --- | --- | --- | --- | --- | --- |
| remaining-ribbons | -50.00 pp | 2 | failed | A1 tool\_call \#5 → B2 output \#5 | equals, tool\_args, tool\_order |

## Scope and policy

- Candidate gate · failed with a minimum success rate of 90.0%.
- Success below 90.0%
- remaining-ribbons: -50.0 pp

The success gate covers all candidate trials. Deltas use only identical task definitions, one vote per task. Missing data stays unavailable. A passing decision does not authorize execution or spending.
