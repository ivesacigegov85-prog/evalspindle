# EvalSpindle · BLOCK

- The candidate did not meet the comparison policy.

**36 matched tasks** · 100.0% baseline coverage · -13.89 pp success change

0 improved · 31 unchanged · 5 regressed

| Matched set | Baseline | Candidate |
| --- | --- | --- |
| Run | 684bef11e20d47b886e5f3c5460744d9 | 684bef11e20d47b886e5f3c5460744d9 |
| Agent | reference | quick |
| Repeats per task | 2 | 2 |
| Paired trials | 72 | 72 |
| Success | 100.0% | 86.1% |
| Output agreement | 100.0% | 100.0% |
| Mean time | 33.02 ms | 52.43 ms |
| Mean cost (USD) | $0.00 | $0.00 |
| Unpriced trials | 0 | 0 |
| Holds (USD) | $0.00 | $0.00 |

The baseline is at least as good on both measures and better on one or both.

The middle 95% of paired task bootstrap estimates spans **-25.00 pp to -2.78 pp** (4,096 resamples, seed 20270101).
This describes sensitivity to task selection. It cannot predict future performance or isolate causes.

## Regressions

| Task | Change | First failed repeat | Status | First difference | Failed checks across repeats |
| --- | --- | --- | --- | --- | --- |
| color-index | -100.00 pp | 1 | failed | A1 output \#5 → B1 output \#5 | equals, schema |
| invoice-round | -100.00 pp | 1 | failed | A1 output \#5 → B1 output \#5 | equals, range |
| net-sales | -100.00 pp | 1 | failed | A1 output \#5 → B1 output \#5 | equals, schema |
| rank-stores | -100.00 pp | 1 | failed | A1 output \#5 → B1 output \#5 | equals |
| tag-scan | -100.00 pp | 1 | failed | A1 output \#5 → B1 output \#5 | equals |

## Scope and policy

- Changed settings · model
- Candidate gate · failed with a minimum success rate of 90.0%.
- Success below 90.0%
- color-index: -100.0 pp
- invoice-round: -100.0 pp
- net-sales: -100.0 pp
- rank-stores: -100.0 pp
- tag-scan: -100.0 pp

The success gate covers all candidate trials. Deltas use only identical task definitions, one vote per task. Missing data stays unavailable. A passing decision does not authorize execution or spending.
