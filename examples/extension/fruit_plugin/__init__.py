"""Trusted extension sample. Loading it registers one adapter, tool and grader."""

from collections import Counter

from evalspindle import Call, Registry, Reply, Tool

VERSION = "0.1.0"


def tally(env, args):
    counts = dict(Counter(args["labels"]))
    env.state["entries"] = len(args["labels"])
    return counts


async def fruit_counter(turn, agent, max_output):
    if turn.observations:
        counts = turn.observations[-1]["result"]
        return Reply(output=[key for key, n in counts.items() if n >= turn.input["minimum"]])
    return Reply(calls=[Call(name="tally", arguments={"labels": turn.input["labels"]})])


def unordered(output, rule, workspace):
    expected = workspace.task.expected
    valid = isinstance(output, list) and all(isinstance(item, str) for item in output)
    passed = valid and Counter(output) == Counter(expected)
    return passed, "Compare label counts independently of order"


def register(registry: Registry):
    registry.tool("tally", Tool("{labels} count labels", tally, version=VERSION))
    registry.adapter("fruit-counter", fruit_counter, version=VERSION)
    registry.grader("unordered", unordered, version=VERSION)
