"""Load model parameters from config/default.toml. Design: docs/TRD.md section 9."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config" / "default.toml"


def load_config(path: Path | str = DEFAULT_PATH, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return the config as nested dicts. Overrides use dotted keys, e.g. {"rules.limit_kmh": 50}."""
    with open(path, "rb") as f:
        config = tomllib.load(f)
    for dotted, value in (overrides or {}).items():
        section, key = dotted.split(".", 1)
        if section not in config or key not in config[section]:
            raise KeyError(f"Unknown config key: {dotted}")
        config[section][key] = value
    return config
