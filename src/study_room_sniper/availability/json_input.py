"""Read saved availability and worker settings without silent field overrides."""

import json
from typing import TextIO


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("duplicate JSON key in availability input")
    return record


def read_json(stream: TextIO) -> object:
    try:
        return json.load(stream, object_pairs_hook=_unique_fields)
    except RecursionError as exc:
        raise ValueError("availability JSON is nested too deeply") from exc
