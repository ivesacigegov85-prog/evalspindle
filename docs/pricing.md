# Price review, consent and budget accounting

The default local programs need no model account. Their API spend is zero. Electricity and infrastructure are outside the estimate. Third-party code without a price card has unknown cost.

## Dated defaults

The following text-only USD rates per million tokens were reviewed **2027-01-01 UTC**. They are an offline snapshot in [pricing.py](../evalspindle/core/pricing.py). Review provider terms, model availability, service tier and context size before each paid experiment.

| Supported preset | Ordinary input | Output | Cached read | Cache write | Source |
| --- | ---: | ---: | ---: | ---: | --- |
| `gpt-6-luna` via Responses or Agents SDK | 0.10 | 0.50 | 0.01 | 0.25 | [OpenAI pricing](https://developers.openai.com/api/docs/pricing/) |
| `claude-haiku-4-5` | 1.00 | 5.00 | 0.10 | 2.00 | [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing) |
| `gemini-3.5-flash-lite` | 0.30 | 2.50 | 0.03 | unavailable | [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite) |

These are standard short-text assumptions. Where cache creation has multiple rates, the built-in write price uses the higher reviewed rate. The transports do not enable a special cache duration or provider tool by default. A lower write tier can therefore make this estimate conservative. Long contexts, priority service, multimodal tokens, explicit cache storage, search, batch pricing, geography, negotiated discounts, credits and taxes need separate review.

The [OpenAI standard pricing table](https://developers.openai.com/api/docs/pricing/) uses the short rate up to 272,000 input tokens including cached input. EvalSpindle caps a trial at 200,000 total tokens and estimates input size before dispatch. On the dated cards, 30-minute OpenAI cache writes and five-minute Anthropic writes would cost 0.125 and 1.25 USD per million respectively. The table above uses their higher reviewed write tiers when duration is ambiguous. Gemini context storage has a separate time-based charge outside this calculator. See [paired workload analysis](analysis.md) before projecting the recorded estimates onto a monthly workload.

A new model or hosted compatible endpoint needs a user-supplied `price` with numeric `input` and `output`, optional `cached` and `write`, a verified `source` and ISO date `as_of`. An entirely zero card is refused for hosted HTTP. Ollama uses the local card. A compatible loopback server may carry an explicit zero card if it truly has no API fees. A local proxy can still relay to a paid backend. Verify the destination and disable cloud features.

## Consent flow

1. Run `evalspindle run -c examples/providers.yaml --quote`. This validates the plan without a model request. Inspect every agent and judge, endpoint, price, maximum spend, repeat count, timeout and tool exposure. Edit the trusted configuration first.
2. If and only if the operator explicitly approves, run the identical command replacing `--quote` with `--approve REVIEWED_CODE`. The code is derived from the plan, engine version, effective prices and extension versions. A different plan requires a fresh review.
3. Never auto-approve in a script. A fingerprint is repeatable, proves no personal identity and is not a one-time access token. Each invocation may incur cost. Set provider-side limits and keep operator approval records when needed.

The browser defaults to local programs. An operator can opt into curated model presets when starting the server. The UI requests a quote, displays an estimate, and requires a separate confirmation checkbox. The server rejects arbitrary endpoint and secret fields in browser configurations. Keys are read from the local process environment.

## Estimation and settlement

- The preview sums each agent/task pairing's smaller bound of the task USD cap and maximum token rate times its token limit, including the judge where selected. It multiplies by repeats and clips the total by run and daily limits. This is a planning estimate. Actual availability can be lower because today's workspace may already have spent or reserved funds.
- Before a metered turn the engine conservatively estimates prompt size using serialized UTF-8 bytes plus 1,024 for protocol overhead. It bounds output by the remaining trial token allowance and the model output cap. Input reservation uses the maximum supported input, read or write rate. The integer ledger rounds reservations and charges up to nanodollars.
- One database transaction checks the cell, run and UTC day against settled amounts plus outstanding holds. SQLite uses an immediate transaction. PostgreSQL serializes budget writes using a transaction-scoped advisory lock. Scope is this database. Separate databases do not share limits.
- Settlement multiplies ordinary input, cached input, cache writes and output by their own rates, sums them and divides by one million. Input counts include reported cache reads and writes. Anthropic's separate counts are normalized into that total. Gemini may derive output from reported total minus prompt usage. Only counts are used for internal reasoning tokens.
- If cache detail is absent the count stays null. Input whose split is unknown is estimated at ordinary input rates. Unknown input or output prevents metered settlement. A disclosed cache category without a price, lost response or interrupted dispatch can leave a hold. The system preserves that exposure and prevents an automatic retry of the affected trial. Inspect `report.exposure` and the provider ledger before taking any further action.
- If reported charges exceed the reserved estimate, record them and stop that trial. An in-flight request can outlive cancellation, and tokenizer differences can exceed the estimator. The platform cannot guarantee a hard cap on a vendor invoice. Configure an account-level hard limit where offered.

The day rolls over at midnight UTC based on reservation time. Charges do not reset by removing an export. Never delete a database to release a hold. There is no automatic refund or provider reconciliation. Archive the records, consult the provider, and account for the unresolved liability before authorizing another run.
