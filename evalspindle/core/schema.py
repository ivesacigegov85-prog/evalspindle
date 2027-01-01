"""A bounded, offline subset of JSON Schema Draft 2020-12."""

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError


def validate_schema(schema: object) -> None:
    if not isinstance(schema, dict):
        raise ValueError("Expected a JSON Schema object")

    def walk(value: object, depth: int = 0) -> None:
        if depth > 24:
            raise ValueError("Schema nesting exceeds limit")
        if isinstance(value, dict):
            if {
                "$ref",
                "$dynamicRef",
                "$recursiveRef",
                "pattern",
                "patternProperties",
            } & value.keys():
                raise ValueError(
                    "References and regular expressions are disabled in portable schemas"
                )
            for child in value.values():
                walk(child, depth + 1)
        elif isinstance(value, list):
            for item in value:
                walk(item, depth + 1)

    walk(schema)
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise ValueError("Invalid Draft 2020-12 schema") from exc
