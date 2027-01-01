# Studio guide

Start with `docker compose up --build -d` or use the [source instructions](deployment.md). The server and all fonts and chart code are local. Open [Studio](http://127.0.0.1:8765). A fresh walkthrough executes ten runs for a total of 257 synthetic trials. Timing data varies with the machine. With no saved trials the interface offers an empty state.

| View | How to use it |
| --- | --- |
| Dashboard | Choose a recent-run window. Switch the trend among pass rate, time and API spend. Inspect counts in the outcome chart and open a run. |
| Agents | Select an adapter guide or create a named revision. Load a saved prompt or type instructions. A run requires distinct agent names. |
| Test Suites | Inspect a benchmark, edit a copy, import a task, add rules and set limits. Save a new version and download its file for Git. |
| Experiments | Save immutable prompt versions. Test revisions against one suite. For the local example, compare Preserve case with Normalize case. |
| Runs | Filter and sort history. Open a run to inspect by-agent totals, gate outcomes, duration distribution, task heatmap and trial evidence. |
| Traces | Select a run, agent, task and repeat. Filter to failures. Step through timestamps or play the recorded sequence. |
| Compare | Select baseline and candidate runs independently. Compare versions, time, estimated cost, radar dimensions, regressions and exclusions. |
| Benchmarks | Browse 12 families, inspect the Core 36 definitions and open the repository catalog. |
| Reports | Download a complete archive or a particular format. |
| Settings | Switch English/Chinese and light/dark. Adjust local run defaults, limits and quality thresholds. |

Use Ctrl+K or Command+K for search. Preferences are stored in browser local storage. Task definitions, saved agents and results are in the server database. Starting a run takes a snapshot of its plan. Pause lets in-flight trials finish. Resume keeps completed checkpoints. A new run using a previous plan creates a new ID.

## Locate the first regression

Create a Core 36 run with Reference first and Quick second. Set two repeats. On the completed result, select **Compare**, then **Regressions**. Select the trace button on the tag extraction row. The first failed trial takes priority. The objective check reports the unexpected spelling and duplicates. All playback controls read recorded data. They cannot change files, call tools or dispatch a model.

![Trace inspector with a failed objective assertion](images/traces.png)

Read **Objective checks** first. One of the two assertions passes in this example. The output has a valid JSON shape but the tags differ from the required values. The trial fails. **Weighted score** separately shows the available dimensions and their saved multipliers. A dash means the dimension was excluded. Two identical mistakes can produce perfect stability. See the [calculation](scorers.md) and a [failure from a real local model](local-models.md).

## Select an agent under a cost limit

Open the details of a multi-agent run. Set a minimum pass rate and an optional cap on mean API spend per trial. The explorer ranks eligible rows by the lowest measured mean cost, breaking ties by pass rate. Tied winners are shown together. Agents with unavailable costs are counted separately. Never infer an infrastructure bill or production accuracy from this display.

For a shorter exercise in an empty database select **Compare local agents**, inspect the estimate, then choose **Start run**. The two local programs complete six trials. The single regression has a **First difference** button. Compare the visible output on the two sides, then open either event. See the [captioned walkthrough](walkthrough.md) for the full 144-trial case.

In Compare, the headline deltas use matching tasks. The radar and scatter plots use the entire selected agent runs, including unmatched cases. Review the excluded definitions and changed settings before interpreting a decline. Open **Monthly cost scenario** and select **Calculate** to apply a hypothetical workload. **Download brief** exports the displayed [decision](analysis.md). Editing inputs disables download until the new calculation finishes.

![Comparison of two locally executed profiles](images/compare.png)

## Edit a suite

Enter a task name and description, JSON input and reference answer. Use the environment fields for initial virtual files and state. Add allowed tools, forbidden names or output fragments, limits and rules. Test with a passing and a failing input. Download the definition and review it in version control.

![Suite editor with a portable task definition](images/suite-editor.png)

The browser never imports Python or executes a local command from a task definition. Such adapters are available through explicitly trusted CLI and SDK workflows.

## Inspect repeatability

On a completed run with at least two repeats, choose **Runs → Repeatability**. Filter by agent, mixed verdicts, persistent failures or changed outcomes. Each numbered link opens that exact trial. The JSON download includes all pairs in the run. See the [repeatability guide](stability.md) for definitions and thresholds.
