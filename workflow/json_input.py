"""Strict JSON input for deterministic workflow previews."""
import json


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field: " + key)
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("Non-finite JSON numbers are not allowed")


def load_json(raw):
    return json.loads(raw, object_pairs_hook=_unique, parse_constant=_invalid_constant)
