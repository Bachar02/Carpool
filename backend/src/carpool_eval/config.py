"""Runtime configuration, validated once at startup (overview §4, CLAUDE.md §18).

Methodology constants are code, not configuration (calculation-spec §14). Only deployment
concerns live here. Errors are actionable and never echo secret values.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CURRENCY_TABLE_PATH = _BACKEND_ROOT / "data" / "iso4217.csv"


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class ConfigurationError(Exception):
    """Raised at startup when the environment is invalid. The message says how to fix it."""


@dataclass(frozen=True, slots=True)
class Settings:
    environment: Environment
    log_level: LogLevel
    currency_table_path: Path


def _parse_enum[E: StrEnum](
    env: Mapping[str, str], name: str, enum_type: type[E], default: E, problems: list[str]
) -> E:
    raw = env.get(name)
    if raw is None or raw == "":
        return default
    try:
        return enum_type(raw)
    except ValueError:
        allowed = ", ".join(member.value for member in enum_type)
        problems.append(f"{name} must be one of: {allowed}.")
        return default


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Read and validate settings from ``env`` (defaults to ``os.environ``).

    All problems are collected and reported together so a misconfigured deployment can be
    fixed in one pass.
    """
    source = os.environ if env is None else env
    problems: list[str] = []

    environment = _parse_enum(source, "CARPOOL_ENV", Environment, Environment.LOCAL, problems)
    log_level = _parse_enum(source, "CARPOOL_LOG_LEVEL", LogLevel, LogLevel.INFO, problems)

    raw_path = source.get("CARPOOL_CURRENCY_TABLE_PATH") or ""
    currency_table_path = Path(raw_path) if raw_path else DEFAULT_CURRENCY_TABLE_PATH
    if not currency_table_path.is_file():
        problems.append(
            "CARPOOL_CURRENCY_TABLE_PATH must point to the ISO 4217 table "
            f"(expected a readable file at {currency_table_path})."
        )

    if problems:
        raise ConfigurationError("Invalid configuration:\n- " + "\n- ".join(problems))
    return Settings(
        environment=environment,
        log_level=log_level,
        currency_table_path=currency_table_path,
    )
