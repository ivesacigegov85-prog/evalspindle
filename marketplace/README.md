# Benchmark marketplace

The catalog is a reviewed list of repository files. Browsing the [index](index.yaml) requires no registry account or background service. Read and pin the revision you intend to use. An entry never auto-installs or auto-activates code.

| Item | Type | Reference or behavior |
| --- | --- | --- |
| [Core 36](../evalspindle/benchmarks/tasks) | Suite | Three independent tasks for each of twelve categories |
| [Accepted parts](../examples/total.yaml) | Task | Sum three batches to 42 with no tool |
| [Repeated fruit](tasks/repeat-fruit.yaml) | Task | Count six labels, return pear and plum in either order, and record the exact tool use |
| [fruit-counter, tally and unordered](../examples/extension/fruit_plugin/__init__.py) | Adapter, tool and grader | Two-turn demo, stateful counting tool and multiset comparison |
| [Labels](datasets/labels.json) | Dataset | Four synthetic label lists with expectations |
| [Triage](templates/triage.py) | Report template | Render a concise failure list from an existing JSON report |
| [Report library](templates/gallery.py) | Report template | Link trusted six-file report sets on a bilingual offline page with recorded gates and regressed task names |

## Use a task

From the repository root with EvalSpindle installed, run `evalspindle run examples/total.yaml`. View definitions through Studio's Benchmarks page or import a data-only task into Test Suites. The marketplace also contains trusted code samples for the CLI.

To try the reviewed extension in a virtual environment, examine the [package metadata](../examples/extension/pyproject.toml) and source first. Use the same environment for installation and execution.

```sh
python -m pip install ./examples/extension
evalspindle run --plugin fruit -c examples/extension.yaml -o artifacts/fruit
python marketplace/templates/triage.py artifacts/fruit/report.json
```

Expect two passes. Each run calls `tally` once and checks the state mutation and result. The CLI activates only the named entry point. The sample depends on the surrounding EvalSpindle installation. A standalone distribution should declare its compatible dependency after official package publication.

## Make an offline report library

After the example above, run `python marketplace/templates/gallery.py -o artifacts/library.html artifacts/fruit`. Open the HTML file locally. To add reports, choose a new output name and list all desired folders in order. Include the original report directories when transferring the page. See the [multi-run example](../docs/reports.md).

## Contribute an entry

1. Choose an original, stable ID. Add a file under the appropriate directory or point to an existing reviewed path. Include provenance, license, a revision, expected results, limits and synthetic data. Never attach account data or API keys.
2. Add one record to [index.yaml](index.yaml). Use a root-relative path, quoted version, short origin statement and dependency IDs from this catalog. A suite directory contains YAML files. A dataset is a JSON list. A template takes exported evidence as input and performs no model calls.
3. Keep declarations data-only. Put executable adapters, tools and graders in a separately reviewed package with an explicit registration function and tests. Document all external effects. Read the [adapter](../docs/adapters.md) and [scoring](../docs/scorers.md) guides.
4. Add a passing and an incorrect case. Verify task limits, muted or missing usage, cleanup and error handling. Run `python scripts/check_catalog.py` and `python -m pytest tests/test_examples.py`. Metadata validation alone cannot assess code safety or confirm licensing.
5. Submit a pull request with the applicable license, source links where relevant, expected checks and commands. If a definition changes, increment its revision and identify the impact on historical comparisons.

See the [contribution guide](../CONTRIBUTING.md) and [operating boundaries](../SECURITY.md). A marketplace listing is a review aid and conveys no guarantee about external tools or services.
