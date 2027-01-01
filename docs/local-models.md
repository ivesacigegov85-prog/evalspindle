# Local CPU experiments

**New in RC2** · [Why one of twelve tool tasks failed](#one-extra-field-changed-the-result) · [Measured counters](evidence/rc2-local.json) · [Cross-run decision](evidence/rc2-contrast.md)

Use the first experiment to compare two models. The [second experiment](#two-turn-tool-use-with-llamacpp) holds the model and prompts fixed and compares the runner's handling of the last tool observation.

## Two models on Ollama

The [local matrix](../examples/local-matrix.yaml) exercises two small instruction models through the same local Ollama protocol. It tests instruction following, arithmetic and tool policy separately. Three synthetic tasks, two agents and two repeats produce twelve trials. This tiny diagnostic cannot rank models generally.

## Reproduce the setup

The recorded run used Ollama 0.40.26 on a Windows CPU, cloud features disabled, temperature 0, 2,048 context tokens, one concurrent request and a 96-token output limit. These are sampled artifacts from the model authors. Download weights separately only if you have reviewed their licenses and have enough disk space. No weights are redistributed here.

| Model | File and source | Verified SHA-256 |
| --- | --- | --- |
| Qwen2.5 0.5B Instruct | [qwen2.5-0.5b-instruct-q4_k_m.gguf](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/blob/main/qwen2.5-0.5b-instruct-q4_k_m.gguf) | `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db` |
| SmolLM2 360M Instruct | [smollm2-360m-instruct-q8_0.gguf](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/blob/main/smollm2-360m-instruct-q8_0.gguf) | `48ab3034d0dd401fbc721eb1df3217902fee7dab9078992d66431f09b7750201` |

Use `Get-FileHash -Algorithm SHA256` on Windows or `shasum -a 256` on macOS or Linux. Work in a separate directory outside the repository. Check the [Ollama import guide](https://docs.ollama.com/import) and [configuration guide](https://docs.ollama.com/faq). Start an isolated process with the following environment values. Choose an unused model storage directory for `OLLAMA_MODELS`. Use the same values for the client shell.

```text
OLLAMA_HOST=127.0.0.1:21435
OLLAMA_NO_CLOUD=1
OLLAMA_NUM_PARALLEL=1
OLLAMA_CONTEXT_LENGTH=2048
```

Start `ollama serve`. In the weights directory, save one [Modelfile](https://docs.ollama.com/modelfile) named `Qwen.local`.

```text
FROM ./qwen2.5-0.5b-instruct-q4_k_m.gguf
PARAMETER temperature 0
PARAMETER num_ctx 2048
```

Create another named `Smol.local` with the same parameters and `FROM ./smollm2-360m-instruct-q8_0.gguf`. In the client shell with the same loopback address, import both local files.

```sh
ollama create es-qwen-local:latest -f Qwen.local
ollama create es-smol-local:latest -f Smol.local
ollama list
```

Return to the repository. With the core installed, run `evalspindle run -c examples/local-matrix.yaml --quote`. Check both destinations, aliases, the count of 12 and the zero API spend limits. Verify that the local server does not relay to an external account. If you approve, replace `--quote` with `--approve REVIEWED_CODE -o artifacts/local-matrix`, using the displayed code. The approval is specific to the configuration. A nonzero quality exit is expected for these models. Review `report.html` and the stored trials before changing any threshold. Stop the separate local service after testing.

### Earlier runner measurements on 2027-01-01 UTC

[Machine-readable measurements](evidence/local-models.json) contain observed counters, timings, task fingerprints and gate results. Model caches had already been exercised. Times include local inference and are specific to the machine and order of trials. Token counts depend on the model tokenizer. Both ran locally with no vendor API fee. Cache write counts were unavailable.

| Model | Passed | Input tokens | Output tokens | Cache reads | Mean duration | Outcome agreement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen | 2/6 | 1,030 | 52 | 827 | 1,045.02 ms | 100% |
| SmolLM2 | 0/6 | 994 | 74 | 854 | 890.51 ms | 100% |

Both missed the 90% gate. The detector paired all three definitions and flagged `add-batches`. Qwen consistently summed the batches. SmolLM2 proposed a tool request with an array where an arguments object was required. The engine rejected it and retained the reported usage. Its separate attempt to call a tool on `copy-color` was blocked by the zero-tool policy.

![Local CPU comparison showing the one regressed task and the two measured agents](images/local-compare.png)

The [trial list](images/local-models-zh.png) and [failed replay](images/local-error-zh.png) show the first SmolLM2 attempt on `add-batches`. The recorded execution error prevented grading. Completion and correctness each scored zero. High scores for efficiency and agreement still contributed to the displayed 66.5% weighted diagnostic. The trial remains an error. Read the [score definitions](scorers.md) before using the diagnostics to tune a policy.

On `calculate-stock`, Qwen returned 29 without invoking the required calculator. The value assertion passed and the tool checks failed. This is a concrete reason to inspect more than an answer string. A 100% agreement score here means each model repeated its behavior, including its mistakes.

A separate copy-label check against the same Qwen weights succeeded via both native [Ollama chat](https://docs.ollama.com/api/chat) and [OpenAI-compatible chat](https://docs.ollama.com/openai). Each response reported 160 input and seven output tokens. A separate judge check used the same model with a synthetic matching output. Its score of 1 was recorded independently of the objective pass. These checks involve local protocols only. They do not exercise hosted OpenAI, Anthropic or Google accounts.

### Repeat with protocol 3

The [current measurements](evidence/ollama-current.json) use the same plan and task hashes. On both agent comparisons, the turn protocol was the only changed field reported in the configuration. Ollama was restarted with a fresh local model store. Each archived measurement includes the UTC time and its actual environment.

| Model | Passed | Input tokens | Output tokens | Cache reads | Mean duration | Execution errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen | 2/6 | 902 | 68 | 522 | 1,633.05 ms | 0 |
| SmolLM2 | 0/6 | 870 | 42 | 465 | 1,158.16 ms | 0 |

The pass rates stayed the same, but the failures changed. With no tools offered, SmolLM2 returned 8 on the sum task, which expected 19. It no longer requested an invalid tool for that task. Returning a malformed label as plain text still failed the exact match. Qwen added markup around the color and again omitted the required calculator on the stock task. Outcome agreement remained 100% for both. Each adapter on the separate two-protocol copy test reported 128 input and seven output tokens. The label was included in that smoke prompt to check transmission and parsing.

### Inspect a judge separately

Two single-answer checks with Qwen 0.5B had a correct objective result but an unavailable judge. In the [case-sensitive pair](../examples/judge-pair.yaml), a more explicit prompt produced a score of 1 on the first trial. The second trial required lowercase text, but the local reference fixture echoed the uppercase input. Its objective check failed. The small model supplied no usable grade. The runner kept the judge score unavailable, recorded its usage separately, and returned quality exit 1. Compare the raw assertions with the judge events before drawing conclusions about model quality.

Use the same offline Ollama setup and run `evalspindle run -c examples/judge-pair.yaml --quote`. The built-in agent supplies the test answers. Only the judge uses the loopback service. After reviewing the two trials, alias, endpoint and zero API budget, replace `--quote` with `--approve REVIEWED_CODE -o artifacts/judge-pair`. The objective fixture intentionally passes one of two checks. The judge may behave differently.

## Two-turn tool use with llama.cpp

The [tool plan](../examples/llama-cpp.yaml) uses three different prompts with the same local model. Each prompt runs twice on two tasks. One requires a lookup and a string answer. The other requires a calculation and a numeric answer. The checks cover the value, arguments, call order and, for the lookup, the retained state. Each trial permits two model turns and one tool call. None of the prompts contain a reference answer for these tasks.

### What changed

In the first eight trials the model got the right observation and immediately tried to repeat the action. Adding a third prompt with unrelated examples did not help. The limit blocked all 12 repeats in that experiment. The runner still included tool instructions and the tool signature in the second request.

Protocol 2 hides exhausted tools and asks for a final answer after the last observation. The dispatch guard still rejects any excess request. The first run after this change passed all 12 trials, but the comparison flagged different installed Python dependencies. A second run using the original dependency environment also passed all 12. For that pair, all three CLI comparisons matched both task fingerprints and reported only the change in `turn_protocol`. Both sides ran on the same loopback server. The plan, objective checks and 90% gate were identical.

| Matched experiment | Passed | Tool requests | Tool results | Input tokens | Output tokens | Cache reads | Mean time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Earlier runner | 0/12 | 24 | 12 | 6,836 | 454 | 4,777 | 11,839.46 ms |
| Protocol 2 | 12/12 | 12 | 12 | 6,500 | 355 | 4,804 | 9,609.39 ms |
| Protocol 3 | 12/12 | 12 | 12 | 6,500 | 355 | 4,325 | 11,370.74 ms |

Protocol 3 also omits tool instructions on a first turn with no available tools. That condition does not apply to this two-turn plan. The fresh run in the same dependency environment confirmed the earlier 12 passes. The [observed counters and trial outcomes](evidence/llama-cpp.json) include the eight-trial pilot and the extra dependency environment. All five archives were checked by replaying 56 recorded trials and reproducing six exports per run. No extra inference was used for replay. API spend was zero and cache writes were unavailable. CPU load, a warmed server cache and request order varied. The timings cannot establish a speedup. Results from these two synthetic tasks do not establish that the change improves other models or tasks.

### Repeat the current configuration

The Windows x86-64 test used the CPU distribution from [llama.cpp b13865](https://github.com/ggml-org/llama.cpp/releases/tag/b13865) and the [Qwen2.5 1.5B Instruct Q4_K_M file](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/main/qwen2.5-1.5b-instruct-q4_k_m.gguf). Check the applicable licenses and verify both SHA-256 digests against the evidence file before starting the [server](https://github.com/ggml-org/llama.cpp/blob/b13865/tools/server/README.md). The model is about 1.12 GB. Keep it outside the checkout.

```sh
llama-server -m qwen2.5-1.5b-instruct-q4_k_m.gguf -a es-qwen-1.5b -c 2048 -np 1 -ngl 0 -t 3 -tb 3 --seed 42 --temp 0 --offline --no-webui --host 127.0.0.1 --port 21436
```

In the repository, run `evalspindle run -c examples/llama-cpp.yaml --quote`. Confirm 12 trials, the intended local server, no key and all three USD limits at zero. Only after reviewing the quote, replace `--quote` with `--approve REVIEWED_CODE -o artifacts/tools-current`. Stop the server after testing. The first experiment and the earlier runner predate the explicit protocol version field. Their recorded reports can still be read. A new execution uses the current protocol and a different approval signature.

When using the offline handoff archive, compare the two saved reports without running a server. Replace both instances of `direct` with `two-turn` or `examples` to inspect the other prompts.

```sh
evalspindle --db :memory: compare artifacts/sample-reports/tools-before/report.json artifacts/sample-reports/tools-after/report.json --base direct --candidate direct
```

### Check three client paths on the same offline server

The optional [local protocol check](../scripts/check_local_protocols.py) exercises the OpenAI Responses and Anthropic Messages request builders and parsers against llama.cpp. It keeps the body and path and substitutes the fixed loopback origin. The third path runs the actual OpenAI Agents SDK with a loopback client. It uses a placeholder credential, disables tracing and redirects, and rejects connections to other destinations. It does not use the benchmark ledger. Use only an offline server that you control.

Install the locked agents extra, start the server above and inspect the preview.

```sh
uv sync --frozen --extra agents
uv run --no-sync python scripts/check_local_protocols.py --quote
```

Verify the fixed address, synthetic input, alias, client versions and zero API estimate. To consent, replace `--quote` with `--approve REVIEWED_CODE`. Three successful answers return exit 0. Exit 1 indicates a mismatch or a client failure. A setup or review error returns 2. Stop the server when finished.

On the [measured protocol checks](evidence/local-protocols.json), the original no-tool prompt still described the tool response format. Each path produced a request for an unavailable `copy` tool. The check never dispatched that action. With protocol 3 the same model returned the requested string on all three paths. Each reported 119 input tokens and 11 output tokens. These are three clients of one local model. Hosted models, authentication, limits, provider billing and network reliability were outside this check.

### RC2 client recheck

The [RC2 measurements](evidence/rc2-loopback.json) repeat this check with two CPU threads and the same model digest and prompt fingerprint. All three clients made one request each and returned the expected label. Each reported 119 input and 11 output tokens. Reported cache reads were 0, 118 and 118 in that order. No client reported cache writes. This test uses an injected SDK client for loopback. Separate [transport tests](../tests/test_providers.py) exercise the built-in client factory with a mock transport, verify closure and reject a redirect without opening a socket.

## One extra field changed the result

The [RC2 runs](evidence/rc2-local.json) used the same local models and synthetic cases as the earlier experiments. Both llama.cpp runs used the plan in [llama-cpp.yaml](../examples/llama-cpp.yaml), the same verified weights, one slot, seed 42 and temperature 0. The two-thread run used `-t 2 -tb 2`. The subsequent three-thread run used the command above. Each used a fresh server process.

| Experiment | Objective passes | Calls | Executed tools | Interpretation |
| --- | --- | --- | --- | --- |
| llama.cpp, two CPU threads | 11/12 | 23 | 11 | The second `examples` repeat failed on `remaining-ribbons`. |
| llama.cpp, three CPU threads | 12/12 | 24 | 12 | All three prompt revisions met the gate on this run. |
| Ollama matrix | 2/12 | 12 | 0 | Qwen passed two of six trials. SmolLM2 passed zero of six. |
| Optional Ollama judge | 1/2 | 4 including local agent turns | 0 | The judge scored one answer and returned no usable score for the other. The objective failure stood. |

In the failed tool trial, the visible JSON object included an extra `turn` key. The text protocol accepts a tool envelope containing only `tool` and optional `arguments`. The runner treated the object as output, dispatched nothing and recorded failures on the value, tool order and supplied arguments. The first observed difference in the [decision brief](evidence/rc2-contrast.md) points to event 5 on both recordings. Selecting the three-thread recording as the control makes this missing action visible. This is a diagnostic pairing, independent of execution order.

![A passing calculation request beside the recorded answer with an extra turn key](images/local-difference.png)

Both runs used identical task hashes and plan content. The experiment has only two tasks and two repeats per prompt. Thread count, machine load and cache effects were not independently controlled. These observations cannot attribute the failure to thread count, establish a model ranking or guarantee identical output from a seed. Record server settings separately from the plan, inspect repeat-level variance and keep a failing observation when a rerun succeeds.

If you have the extended offline bundle, open `CURRENT.html` or run the following from its root. The first command verifies four sets, 38 trials and 24 files. In the second command the agent name `examples` selects the third prompt on both sides.

```sh
evalspindle review artifacts/rc2-reports --check
evalspindle analyze artifacts/rc2-reports/tools-3t/report.json artifacts/rc2-reports/tools-2t/report.json --base examples --candidate examples --max-drop 0
```

Without the bundle, follow the model setup above and supply your own two report paths. The repository contains measured summaries, the decision and documentation images. Full reports contain visible input and output, so review them before sharing.
