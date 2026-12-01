"""Validator for Antigravity / agentskills.io interactive skill packages."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from the_colonel.config import find_repo_root
from the_colonel.phases import parse_frontmatter

SKILL_NAME_PATTERN = re.compile(r"^[a-z0-9-]+$")
MAX_SKILL_NAME_LEN = 64
MAX_DESCRIPTION_LEN = 1024
MAX_SKILL_LINES = 500


@dataclass(frozen=True)
class SkillInfo:
    """Validated metadata for a single ``.agents/skills/<name>/SKILL.md``."""

    name: str
    description: str
    folder_name: str
    path: Path
    line_count: int


def validate_skill_file(skill_md: Path) -> tuple[SkillInfo | None, list[str]]:
    """Validate a single ``SKILL.md`` file against Antigravity & agentskills.io constraints."""
    errors: list[str] = []
    text = skill_md.read_text(encoding="utf-8")
    lines = text.splitlines()
    line_count = len(lines)
    folder_name = skill_md.parent.name

    try:
        meta, _ = parse_frontmatter(text)
    except yaml.YAMLError as exc:
        return None, [f"{skill_md}: invalid YAML frontmatter ({exc})"]

    if meta is None:
        return None, [f"{skill_md}: missing YAML frontmatter"]

    name = meta.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append(f"{skill_md}: frontmatter 'name' must be a non-empty string")
    else:
        if len(name) > MAX_SKILL_NAME_LEN:
            errors.append(
                f"{skill_md}: skill name '{name}' exceeds {MAX_SKILL_NAME_LEN} characters"
            )
        if not SKILL_NAME_PATTERN.match(name):
            errors.append(
                f"{skill_md}: skill name '{name}' must match ^[a-z0-9-]+$"
            )
        if name != folder_name:
            errors.append(
                f"{skill_md}: skill name '{name}' does not match parent folder '{folder_name}'"
            )

    description = meta.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append(f"{skill_md}: frontmatter 'description' must be a non-empty string")
    elif len(description) > MAX_DESCRIPTION_LEN:
        errors.append(
            f"{skill_md}: frontmatter 'description' exceeds {MAX_DESCRIPTION_LEN} characters "
            f"({len(description)})"
        )

    if line_count >= MAX_SKILL_LINES:
        errors.append(
            f"{skill_md}: exceeds {MAX_SKILL_LINES}-line conciseness limit ({line_count} lines)"
        )

    if errors:
        return None, errors

    return (
        SkillInfo(
            name=str(name),
            description=str(description).strip(),
            folder_name=folder_name,
            path=skill_md,
            line_count=line_count,
        ),
        [],
    )


def validate_skills_dir(
    skills_dir: Path | None = None,
    repo_root: Path | None = None,
) -> tuple[list[SkillInfo], list[str]]:
    """Validate all skills under ``.agents/skills/``.

    Returns ``([], [])`` gracefully if ``.agents/skills/`` does not exist yet.
    """
    root = repo_root or find_repo_root()
    directory = skills_dir if skills_dir is not None else (root / ".agents" / "skills")
    if not directory.is_dir():
        return [], []

    skills: list[SkillInfo] = []
    errors: list[str] = []
    seen_names: set[str] = set()

    for entry in sorted(directory.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        skill_md = entry / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"{entry}: skill directory missing SKILL.md")
            continue
        info, file_errors = validate_skill_file(skill_md)
        errors.extend(file_errors)
        if info is not None:
            if info.name in seen_names:
                errors.append(f"{skill_md}: duplicate skill name '{info.name}'")
            seen_names.add(info.name)
            skills.append(info)

    return skills, errors
