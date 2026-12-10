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
from urllib.parse import urlsplit

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CURRENCY_TABLE_PATH = _BACKEND_ROOT / "data" / "iso4217.csv"
DEFAULT_LOOKUP_DATA_DIR = _BACKEND_ROOT / "data" / "lookups"
DEFAULT_ROUTE_MODEL_PATH = _BACKEND_ROOT / "data" / "models" / "route-model-v1.json"
DEFAULT_PHOTON_URL = "https://photon.komoot.io"
DEFAULT_VALHALLA_URL = "https://valhalla1.openstreetmap.de"
_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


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
class ProviderSettings:
    enabled: bool
    base_url: str
    timeout_seconds: int


@dataclass(frozen=True, slots=True)
class Settings:
    environment: Environment
    log_level: LogLevel
    currency_table_path: Path
    lookup_data_dir: Path
    photon: ProviderSettings
    valhalla: ProviderSettings
    route_model_path: Path  # may not exist: predictions are then unavailable


def _is_allowed_url(url: str) -> bool:
    """HTTPS, or plain HTTP to loopback only. No credentials, query or fragment."""
    try:
        parts = urlsplit(url)
        _ = parts.port  # raises on an invalid port
    except ValueError:
        return False
    if not parts.hostname or any(char.isspace() or char in "@?#\\" for char in url):
        return False
    return parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in _LOOPBACK_HOSTS)


def _parse_provider(
    env: Mapping[str, str], name: str, default_url: str, default_timeout: int, problems: list[str]
) -> ProviderSettings:
    enabled = env.get(f"CARPOOL_{name}_ENABLED") or "true"
    if enabled not in ("true", "false"):
        problems.append(f"CARPOOL_{name}_ENABLED must be one of: true, false.")
    url = env.get(f"CARPOOL_{name}_URL") or default_url
    if not _is_allowed_url(url):
        problems.append(
            f"CARPOOL_{name}_URL must be an https URL (http only for loopback) "
            "without credentials, query or fragment."
        )
    raw_timeout = env.get(f"CARPOOL_{name}_TIMEOUT_SECONDS") or str(default_timeout)
    timeout = default_timeout
    if raw_timeout.isascii() and raw_timeout.isdigit() and 1 <= int(raw_timeout) <= 60:
        timeout = int(raw_timeout)
    else:
        problems.append(f"CARPOOL_{name}_TIMEOUT_SECONDS must be a whole number from 1 to 60.")
    return ProviderSettings(enabled == "true", url, timeout)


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

    raw_data_dir = source.get("CARPOOL_LOOKUP_DATA_DIR") or ""
    lookup_data_dir = Path(raw_data_dir) if raw_data_dir else DEFAULT_LOOKUP_DATA_DIR
    if raw_data_dir and not lookup_data_dir.is_dir():
        problems.append("CARPOOL_LOOKUP_DATA_DIR must point to an existing directory.")
    raw_model_path = source.get("CARPOOL_ROUTE_MODEL_PATH") or ""
    route_model_path = Path(raw_model_path) if raw_model_path else DEFAULT_ROUTE_MODEL_PATH
    if raw_model_path and not route_model_path.is_file():
        problems.append("CARPOOL_ROUTE_MODEL_PATH must point to an existing file.")
    photon = _parse_provider(source, "PHOTON", DEFAULT_PHOTON_URL, 3, problems)
    valhalla = _parse_provider(source, "VALHALLA", DEFAULT_VALHALLA_URL, 10, problems)

    if problems:
        raise ConfigurationError("Invalid configuration:\n- " + "\n- ".join(problems))
    return Settings(
        environment=environment,
        log_level=log_level,
        currency_table_path=currency_table_path,
        lookup_data_dir=lookup_data_dir,
        photon=photon,
        valhalla=valhalla,
        route_model_path=route_model_path,
    )
