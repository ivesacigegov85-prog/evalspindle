# Executable examples

Run these from the checkout root inside an environment with the core installed. Relative suite paths in plan files resolve from the plan's directory. Start with the [quickstart](../docs/quickstart.md).

| Example command | Expected evidence |
| --- | --- |
| `python -m examples.quickstart` | JSON round trip and five intentional Quick regressions against Reference |
| `evalspindle run examples/total.yaml` | 42, exact value plus integer schema |
| `evalspindle run examples/meter.json` | 42, one calculation with a bounded result |
| `evalspindle run -c examples/prompts.yaml` | Original prompt fails all three repetitions, normalized prompt passes all three |
| `evalspindle run -c examples/python.yaml` | Trusted Python callable returns 42 using the simulated calculator |
| `evalspindle run -c examples/command.yaml` | JSON subprocess returns 42. Unreported usage stays unavailable. |
| `evalspindle run --plugin fruit -c examples/extension.yaml` | After [extension installation](../marketplace/README.md), both repeats return the qualifying labels |

## Review-only network examples

These commands compute estimates without dispatch. A real run depends on the selected endpoint, model and credentials. Inspect the plan and remove any providers you do not intend to evaluate. Check the [billing guide](../docs/pricing.md) before using a reviewed approval code.

```sh
evalspindle run -c examples/providers.yaml --quote
evalspindle run -c examples/ollama.yaml --quote
evalspindle run -c examples/local-matrix.yaml --quote
evalspindle run -c examples/llama-cpp.yaml --quote
evalspindle run -c examples/compatible.yaml --quote
evalspindle run -c examples/judge.yaml --quote
evalspindle run -c examples/judge-pair.yaml --quote
```

See [the two-model and tool protocol experiments](../docs/local-models.md) for CPU-only inference. Use [the adapter guide](../docs/adapters.md) for integrating an existing agent. Never put a real credential in these files.

## Reproduce a mixed verdict

Run `python -m examples.repeats` from the checkout root. The second request intentionally drops a batch. Follow the printed commands to [diagnose the failure](../docs/stability.md) and replay trial 2. The enforced stability gate should exit 1.
