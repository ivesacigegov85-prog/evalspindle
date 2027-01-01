# Connect an agent

An adapter is called once per observable turn. It receives the public `Turn`, its own `AgentSpec` and an output token limit. It returns a `Reply`. An agent sees the description, input, allowed tool signatures, forbidden items, prompt, turn number and prior observations. Assertions and references stay with the evaluator. See the [Turn](schemas/turn.schema.json) and [Reply](schemas/reply.schema.json) schemas.

## Built-in transports

| Adapter | Protocol and configuration | Secret source |
| --- | --- | --- |
| `openai` | [Responses](https://developers.openai.com/api/reference/resources/responses/methods/create/), text input, `store=false` | `OPENAI_API_KEY` |
| `openai-agents` | [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/running_agents/) with one SDK turn per request. Install the `agents` extra. [SDK trace export](https://openai.github.io/openai-agents-python/tracing/) is disabled for the run. | `OPENAI_API_KEY` |
| `anthropic` | [Messages](https://platform.claude.com/docs/en/api/messages/create), text content blocks and explicit output limit | `ANTHROPIC_API_KEY` |
| `gemini` | [generateContent](https://ai.google.dev/api/generate-content), text parts and [usage metadata](https://ai.google.dev/gemini-api/docs/tokens) | `GEMINI_API_KEY` |
| `ollama` | [Local chat](https://docs.ollama.com/api/chat) at `http://127.0.0.1:11434/api/chat` by default. Loopback only. Disable cloud features and preinstall a local model. | None |
| `compatible` | [Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create/) with text messages, `max_tokens` and a base URL including `/v1`. Check endpoint compatibility first. | `COMPATIBLE_API_KEY` for hosted endpoints. No automatic credential on loopback. |
| `python` | Importable `package.module:function` in a fresh isolated-interpreter subprocess | Minimal child environment |
| `command` | Trusted argv vector, one turn over UTF-8 stdin and stdout | Minimal child environment |

The direct HTTP adapters are independent of OpenAI's optional Python SDK. Check the [macOS installation notes](deployment.md) before choosing the `agents` extra on an Intel Mac.

The text transports share a JSON protocol across providers. Each response should be a single object such as `{"tool":"read","arguments":{"path":"notes.txt"}}` or `{"final":{"units":42}}`. EvalSpindle mediates calls, appends observations and sends a new turn. A plain visible answer can still be scored. This measures a common text-mediated tool interface. Native tool-choice policies, computer-use surfaces, audio, server-side tools and opaque SDK sub-agent traces are outside this benchmark. No hidden reasoning is requested. Public response extraction excludes provider-only thought blocks.

Tool availability is per turn. Starting with protocol 2, `Turn.tools` is empty when the trial has no remaining tool budget, even on a retry. After the last permitted observation the text adapter asks for the final answer only. Protocol 3 also omits the tool request example on a first turn without actions. A second request beyond the limit is still rejected before dispatch. Inspect `available_tools` and `remaining_tools` on the request event, then compare `tool_call` attempts with actual `tool_result` events. See the [local experiment](local-models.md).

Protocol changes invalidate previous approvals and change the resume identity. Finish a paused trial with the original binary or start a new run after reviewing the new quote. Completed reports remain readable. An absent `environment.turn_protocol` identifies an earlier record without a version field.

For a provider-specific integration inspect [the implementation](../evalspindle/adapters/providers.py) and [transport tests](../tests/test_providers.py). HTTP redirects and environment-derived proxies are disabled on direct HTTPX transports. The optional Agents SDK manages its own client. Review your network trust boundary separately.

## Price review

```sh
evalspindle run -c examples/providers.yaml --quote
evalspindle run -c examples/ollama.yaml --quote
```

These commands do not dispatch. Choose only the agent you intend to use. Inspect the destination, displayed rates, input sensitivity and budget before approving a run. Environment variable names may be overridden with `key_env` in trusted plans. Never put the key itself in a file, prompt, argument, endpoint or report. Changing any configuration field changes the approval fingerprint. See [pricing and budgets](pricing.md).

## Python and command agents

Run from the repository root.

```sh
evalspindle run -c examples/python.yaml
evalspindle run -c examples/command.yaml
```

A Python worker imports the configured function using the invoking directory on its module search path. The function receives a dictionary. It can be synchronous or asynchronous and returns a reply dictionary or Pydantic reply. The [sample](../examples/local_agent.py) asks for a calculation once, then forwards the observation. State across turns belongs in observations or in an explicitly designed external system.

A command receives a JSON Turn followed by a newline, then EOF. Write one JSON Reply to stdout, with a maximum of 1,000,000 bytes. Use `{"calls":[{"name":"list","arguments":{}}]}` or `{"output":42}`. Usage is optional. `EVALSPINDLE_MAX_OUTPUT_TOKENS` is passed to the worker. Nonzero exit or invalid JSON records an error. Standard error is discarded to reduce disclosure. The temporary working directory changes every turn. Use an absolute executable or one on PATH. Do not assume relative scripts survive the directory change.

A subprocess is an isolation aid for environment setup and timeout cleanup. It has host permissions. Keep plans with executable entries under code review. External network or filesystem activity inside trusted code cannot be fully observed, metered or prevented by the engine.

## Register an in-process adapter

```python
from evalspindle import AgentSpec, Engine, Plan, Registry, Reply, Store, Suite, Task

async def counter(turn, agent, output_limit):
    return Reply(output=sum(turn.input["values"]))

registry = Registry()
registry.adapter("counter", counter, version="1")
task = Task(id="add", name="Count", description="Add all values",
            input={"values": [4, 9]}, expected=13)
agent = AgentSpec(name="count-v1", adapter="counter", model="integer-sum")
with Store(":memory:") as store:
    report = Engine(store, registry).run(Plan(suite=Suite(name="Counts", tasks=[task]), agents=[agent]))
    assert report.results[0].output == 13
    assert report.results[0].cost_usd is None
```

In-process adapters should cooperate with asyncio cancellation. They run trusted code, so a blocking function can stall other workers. No package is activated implicitly. Package a `register(registry)` function under the `evalspindle.plugins` entry point group and load its name explicitly with `--plugin`. Include a version, a negative test, timeouts and a statement of external effects. See [the sample package](../examples/extension/pyproject.toml).
