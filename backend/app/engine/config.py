"""Load and validate externalized engine configuration from rules.yaml."""
from __future__ import annotations

import copy
import pathlib
from functools import lru_cache
from typing import Any

import yaml

DEFAULT_RULES_PATH = pathlib.Path(__file__).resolve().parent / "rules.yaml"


@lru_cache(maxsize=4)
def _load_cached(path_str: str) -> dict[str, Any]:
    with open(path_str, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid rules YAML at {path_str}")
    return data


def load_rules(path: pathlib.Path | str = DEFAULT_RULES_PATH) -> dict[str, Any]:
    """Return a deep copy of parsed rules.yaml so callers/tests can safely inspect or customize."""
    return copy.deepcopy(_load_cached(str(pathlib.Path(path).resolve())))
