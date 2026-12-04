"""Static checks of ``contracts/openapi.yaml`` itself.

The full OpenAPI 3.1 document validation runs separately with
``uvx openapi-spec-validator contracts/openapi.yaml`` (plan §6; a dev tool, not a dependency).
"""

from __future__ import annotations

import re
from typing import Any

from jsonschema import Draft202012Validator

from tests.contract.conformance import SCHEMA_NAMES, ecma_regex, openapi_document

REF_PATTERN = re.compile(r"#/components/(schemas|responses)/([A-Za-z0-9_]+)")


def _walk(node: object) -> list[tuple[str, Any]]:
    found: list[tuple[str, Any]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            found.append((key, value))
            found += _walk(value)
    elif isinstance(node, list):
        for item in node:
            found += _walk(item)
    return found


def test_contract_version_is_1_0_0() -> None:
    document = openapi_document()
    assert document["openapi"] == "3.1.0"
    assert document["info"]["version"] == "1.0.0"


def test_every_ref_resolves() -> None:
    document = openapi_document()
    refs = [value for key, value in _walk(document) if key == "$ref"]
    assert refs
    for ref in refs:
        match = REF_PATTERN.fullmatch(ref)
        assert match, f"unexpected $ref form {ref!r}"
        assert match.group(2) in document["components"][match.group(1)], f"unresolved {ref}"


def test_every_component_schema_is_valid_draft_2020_12() -> None:
    components = openapi_document()["components"]
    for name in components["schemas"]:
        Draft202012Validator.check_schema(
            {"$ref": f"#/components/schemas/{name}", "components": components}
        )
        Draft202012Validator.check_schema(components["schemas"][name])


def test_harness_schemas_exist() -> None:
    schemas = openapi_document()["components"]["schemas"]
    for name in SCHEMA_NAMES:
        assert name in schemas


def test_every_pattern_compiles_under_ecma_translation() -> None:
    patterns = [value for key, value in _walk(openapi_document()) if key == "pattern"]
    assert patterns
    for pattern in patterns:
        assert isinstance(pattern, str)
        ecma_regex(pattern)


def test_operations_match_the_documented_endpoints() -> None:
    paths = openapi_document()["paths"]
    assert set(paths) == {"/v1/evaluations", "/v1/reference", "/health"}
    assert set(paths["/v1/evaluations"]) == {"post"}
    assert set(paths["/v1/reference"]) == {"get"}
    assert set(paths["/health"]) == {"get"}
