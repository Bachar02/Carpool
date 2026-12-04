"""API test helpers: an app wired to the real ISO 4217 table and a fixed clock."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from carpool_eval.config import load_settings
from carpool_eval.main import create_app, fixed_clock

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_DIR = REPO_ROOT / "contracts" / "fixtures" / "evaluations"
DEFAULT_NOW = datetime(2026, 12, 3, 12, 0, 0, tzinfo=UTC)

type ClientFactory = Callable[[datetime], TestClient]


def load_fixture(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data: dict[str, Any] = json.load(handle)
    return data


def evaluation_fixture_paths() -> list[Path]:
    return sorted(p for p in FIXTURE_DIR.glob("*.json") if p.name[0] in "ex")


def parse_timestamp(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


@pytest.fixture
def make_client() -> ClientFactory:
    settings = load_settings({"CARPOOL_ENV": "test"})

    def factory(now: datetime = DEFAULT_NOW) -> TestClient:
        return TestClient(create_app(settings=settings, clock=fixed_clock(now)))

    return factory


@pytest.fixture
def client(make_client: ClientFactory) -> TestClient:
    return make_client(DEFAULT_NOW)


def post_json(client: TestClient, body: object) -> Any:
    return client.post(
        "/v1/evaluations",
        content=json.dumps(body),
        headers={"content-type": "application/json"},
    )


def base_request() -> dict[str, Any]:
    """Fixture E1's request: a valid baseline to mutate in tests."""
    request: dict[str, Any] = load_fixture(FIXTURE_DIR / "e01-metric-gasoline-within-range.json")[
        "request"
    ]
    return request
