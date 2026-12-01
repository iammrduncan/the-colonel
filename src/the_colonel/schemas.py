"""JSON Schema Draft 2020-12 loader and validator utilities."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from the_colonel.config import find_repo_root


def list_schema_paths(repo_root: Path | None = None) -> list[Path]:
    """Return sorted paths to all ``schemas/*.schema.json`` files."""
    root = repo_root or find_repo_root()
    schemas_dir = root / "schemas"
    if not schemas_dir.is_dir():
        return []
    return sorted(schemas_dir.glob("*.schema.json"))


def load_schema(schema_name: str, repo_root: Path | None = None) -> dict[str, Any]:
    """Load a JSON Schema by short name (e.g. ``benchmark_result``) or filename."""
    root = repo_root or find_repo_root()
    filename = schema_name if schema_name.endswith(".schema.json") else f"{schema_name}.schema.json"
    schema_path = root / "schemas" / filename
    with schema_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Schema at {schema_path} must be a JSON object")
    return data


def validate_schema_file(schema_path: Path) -> list[str]:
    """Validate that a schema file is valid JSON and a valid Draft 2020-12 schema."""
    try:
        with schema_path.open("r", encoding="utf-8") as handle:
            schema = json.load(handle)
    except Exception as exc:  # noqa: BLE001
        return [f"{schema_path.name}: invalid JSON ({exc})"]

    if not isinstance(schema, dict):
        return [f"{schema_path.name}: top-level schema must be a JSON object"]

    try:
        Draft202012Validator.check_schema(schema)
    except Exception as exc:  # noqa: BLE001
        return [f"{schema_path.name}: invalid Draft 2020-12 schema ({exc})"]

    return []


def validate_all_schemas(repo_root: Path | None = None) -> list[str]:
    """Validate every schema file in ``schemas/``."""
    paths = list_schema_paths(repo_root)
    if not paths:
        return ["No *.schema.json files found in schemas/"]
    errors: list[str] = []
    for path in paths:
        errors.extend(validate_schema_file(path))
    return errors


def validate_instance(
    instance: dict[str, Any],
    schema_name: str,
    repo_root: Path | None = None,
) -> list[str]:
    """Validate an in-memory dictionary against a named Draft 2020-12 schema."""
    schema = load_schema(schema_name, repo_root=repo_root)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors: list[str] = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path)):
        location = ".".join(str(part) for part in err.absolute_path) or "<root>"
        errors.append(f"{schema_name}@{location}: {err.message}")
    return errors


def validate_json_file(
    json_path: Path,
    schema_name: str,
    repo_root: Path | None = None,
) -> list[str]:
    """Load a JSON file and validate it against ``schema_name``."""
    try:
        with json_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except Exception as exc:  # noqa: BLE001
        return [f"{json_path}: failed to parse JSON ({exc})"]

    if not isinstance(payload, dict):
        return [f"{json_path}: expected JSON object at top level"]
    return validate_instance(payload, schema_name, repo_root=repo_root)
