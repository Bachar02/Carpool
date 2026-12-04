from __future__ import annotations

from pathlib import Path

import pytest

from carpool_eval.config import (
    DEFAULT_CURRENCY_TABLE_PATH,
    ConfigurationError,
    Environment,
    LogLevel,
    load_settings,
)


def test_load_settings_uses_defaults_when_environment_empty(tmp_path: Path) -> None:
    table = tmp_path / "iso4217.csv"
    table.write_text("code\n", encoding="utf-8")
    settings = load_settings({"CARPOOL_CURRENCY_TABLE_PATH": str(table)})
    assert settings.environment is Environment.LOCAL
    assert settings.log_level is LogLevel.INFO
    assert settings.currency_table_path == table


def test_load_settings_reports_all_problems_together() -> None:
    with pytest.raises(ConfigurationError) as excinfo:
        load_settings(
            {
                "CARPOOL_ENV": "prod",
                "CARPOOL_LOG_LEVEL": "verbose",
                "CARPOOL_CURRENCY_TABLE_PATH": "does/not/exist.csv",
            }
        )
    message = str(excinfo.value)
    assert "CARPOOL_ENV must be one of: local, test, staging, production." in message
    assert "CARPOOL_LOG_LEVEL must be one of" in message
    assert "CARPOOL_CURRENCY_TABLE_PATH" in message


def test_load_settings_accepts_explicit_values(tmp_path: Path) -> None:
    table = tmp_path / "t.csv"
    table.write_text("x", encoding="utf-8")
    settings = load_settings(
        {
            "CARPOOL_ENV": "production",
            "CARPOOL_LOG_LEVEL": "WARNING",
            "CARPOOL_CURRENCY_TABLE_PATH": str(table),
        }
    )
    assert settings.environment is Environment.PRODUCTION
    assert settings.log_level is LogLevel.WARNING


def test_default_currency_table_path_is_inside_backend_data() -> None:
    assert DEFAULT_CURRENCY_TABLE_PATH.parent.name == "data"
    assert DEFAULT_CURRENCY_TABLE_PATH.name == "iso4217.csv"
