"""Explicit environment selection.

Every pipeline must know which environment it writes to. There is no silent default: a missing
or unknown value fails the task instead of risking a write to the wrong place.
"""

from __future__ import annotations

VALID_ENVIRONMENTS = ("local", "dev", "prod")
ENV_VARIABLE = "lakehouse_env"


def validate_environment(value: str | None) -> str:
    if value not in VALID_ENVIRONMENTS:
        raise ValueError(f"Airflow Variable '{ENV_VARIABLE}' must be one of {VALID_ENVIRONMENTS}, got {value!r}")
    return value


def lakehouse_env() -> str:
    from airflow.sdk import Variable

    return validate_environment(Variable.get(ENV_VARIABLE, default=None))
