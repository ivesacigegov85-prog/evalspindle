"""An isolated Python worker receives only the public Turn as a dictionary."""


def respond(turn):
    observations = turn["observations"]
    if observations:
        return {"output": observations[-1]["result"]}
    data = turn["input"]
    args = {key: data[key] for key in ("expression", "variables")}
    return {"calls": [{"name": "calculate", "arguments": args}]}
