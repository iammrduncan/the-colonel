"""Phase document YAML frontmatter and markdown checklist parser."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from the_colonel.config import find_repo_root

VALID_PHASE_STATUSES: tuple[str, ...] = ("planned", "in_progress", "completed", "blocked")
REQUIRED_FRONTMATTER_KEYS: tuple[str, ...] = (
    "id",
    "number",
    "title",
    "slug",
    "status",
    "depends_on",
    "outputs",
)

_CHECKED_RE = re.compile(r"^\s*[-*]\s+\[[xX]\]\s+", re.MULTILINE)
_UNCHECKED_RE = re.compile(r"^\s*[-*]\s+\[\s\]\s+", re.MULTILINE)


@dataclass(frozen=True)
class PhaseInfo:
    """Parsed metadata and checklist progress for a single phase file."""

    id: str
    number: int
    title: str
    slug: str
    status: str
    depends_on: tuple[str, ...]
    outputs: tuple[str, ...]
    path: Path
    checked_items: int
    unchecked_items: int

    @property
    def total_items(self) -> int:
        return self.checked_items + self.unchecked_items


def parse_frontmatter(text: str) -> tuple[dict[str, Any] | None, str]:
    """Split leading YAML frontmatter from Markdown body."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text

    end_index: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_index = idx
            break

    if end_index is None:
        return None, text

    raw_yaml = "\n".join(lines[1:end_index])
    body = "\n".join(lines[end_index + 1 :])
    parsed = yaml.safe_load(raw_yaml)
    if not isinstance(parsed, dict):
        return None, body
    return parsed, body


def parse_phase_file(path: Path) -> tuple[PhaseInfo | None, list[str]]:
    """Parse and validate a single ``docs/phases/NN-*.md`` file."""
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")

    try:
        meta, body = parse_frontmatter(text)
    except yaml.YAMLError as exc:
        return None, [f"{path.name}: invalid YAML frontmatter ({exc})"]

    if meta is None:
        return None, [f"{path.name}: missing or malformed YAML frontmatter"]

    for key in REQUIRED_FRONTMATTER_KEYS:
        if key not in meta:
            errors.append(f"{path.name}: frontmatter missing required key '{key}'")

    status = meta.get("status")
    if status not in VALID_PHASE_STATUSES:
        errors.append(
            f"{path.name}: invalid status '{status}' (expected one of {VALID_PHASE_STATUSES})"
        )

    number = meta.get("number")
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        errors.append(f"{path.name}: 'number' must be a positive integer")

    depends_on = meta.get("depends_on")
    if not isinstance(depends_on, list) or not all(isinstance(d, str) for d in depends_on):
        errors.append(f"{path.name}: 'depends_on' must be a list of phase ID strings")

    outputs = meta.get("outputs")
    if not isinstance(outputs, list) or not all(isinstance(o, str) for o in outputs):
        errors.append(f"{path.name}: 'outputs' must be a list of output path strings")

    for str_key in ("id", "title", "slug"):
        val = meta.get(str_key)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{path.name}: '{str_key}' must be a non-empty string")

    if errors:
        return None, errors

    checked = len(_CHECKED_RE.findall(body))
    unchecked = len(_UNCHECKED_RE.findall(body))

    info = PhaseInfo(
        id=str(meta["id"]).strip(),
        number=int(meta["number"]),
        title=str(meta["title"]).strip(),
        slug=str(meta["slug"]).strip(),
        status=str(meta["status"]).strip(),
        depends_on=tuple(str(d) for d in meta["depends_on"]),
        outputs=tuple(str(o) for o in meta["outputs"]),
        path=path,
        checked_items=checked,
        unchecked_items=unchecked,
    )
    return info, []


def load_phases(
    phases_dir: Path | None = None,
    repo_root: Path | None = None,
) -> tuple[list[PhaseInfo], list[str]]:
    """Load and validate all phase files from ``docs/phases/``.

    Gracefully returns ``([], [])`` if the directory does not exist yet or contains no files.
    """
    root = repo_root or find_repo_root()
    directory = phases_dir if phases_dir is not None else (root / "docs" / "phases")
    if not directory.is_dir():
        return [], []

    md_files = sorted(p for p in directory.glob("*.md") if p.name.lower() != "readme.md")
    if not md_files:
        return [], []

    phases: list[PhaseInfo] = []
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_numbers: set[int] = set()

    for md_path in md_files:
        info, file_errors = parse_phase_file(md_path)
        errors.extend(file_errors)
        if info is None:
            continue
        if info.id in seen_ids:
            errors.append(f"{md_path.name}: duplicate phase id '{info.id}'")
        seen_ids.add(info.id)
        if info.number in seen_numbers:
            errors.append(f"{md_path.name}: duplicate phase number {info.number}")
        seen_numbers.add(info.number)
        phases.append(info)

    phases.sort(key=lambda p: (p.number, p.path.name))

    valid_ids = {p.id for p in phases}
    for phase in phases:
        for dep in phase.depends_on:
            if dep not in valid_ids:
                errors.append(f"{phase.path.name}: unknown depends_on phase id '{dep}'")

    return phases, errors


def format_phases_table(phases: list[PhaseInfo]) -> str:
    """Format phases into a clean Markdown status table."""
    if not phases:
        return "No phase files found in docs/phases/."

    lines = [
        "| # | ID | Phase | Status | Checklist | File |",
        "|---:|---|---|---|---|---|",
    ]
    for phase in phases:
        checklist = f"{phase.checked_items}/{phase.total_items}"
        lines.append(
            f"| {phase.number:02d} | `{phase.id}` | {phase.title} | `{phase.status}` | "
            f"{checklist} | `{phase.path.name}` |"
        )
    return "\n".join(lines)
