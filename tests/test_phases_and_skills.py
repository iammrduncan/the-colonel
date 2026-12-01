"""Tests for phase frontmatter parsing and interactive skill package validation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from the_colonel.config import find_repo_root
from the_colonel.phases import format_phases_table, load_phases
from the_colonel.skills import validate_skill_file, validate_skills_dir


class TestPhasesAndSkills(unittest.TestCase):
    def test_phases_missing_or_empty_dir_is_graceful(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does_not_exist"
            phases, errs = load_phases(phases_dir=missing)
            self.assertEqual(phases, [])
            self.assertEqual(errs, [])
            self.assertIn("No phase files found", format_phases_table(phases))

            empty = Path(tmp) / "empty"
            empty.mkdir()
            phases_e, errs_e = load_phases(phases_dir=empty)
            self.assertEqual(phases_e, [])
            self.assertEqual(errs_e, [])

    def test_phases_valid_and_checklists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_dir = Path(tmp)
            (p_dir / "01-plan.md").write_text(
                "---\n"
                "id: phase-01\n"
                "number: 1\n"
                "title: High-Level Plan\n"
                "slug: high-level-plan\n"
                "status: completed\n"
                "depends_on: []\n"
                "outputs:\n"
                "  - docs/high-level-plan.md\n"
                "---\n"
                "- [x] Write directive\n"
                "- [X] Write master plan\n"
                "- [ ] Review ADR\n",
                encoding="utf-8",
            )
            (p_dir / "02-scaffold.md").write_text(
                "---\n"
                "id: phase-02\n"
                "number: 2\n"
                "title: Repo Scaffold\n"
                "slug: repo-scaffold\n"
                "status: in_progress\n"
                "depends_on:\n"
                "  - phase-01\n"
                "outputs:\n"
                "  - pyproject.toml\n"
                "---\n"
                "- [ ] Finish tests\n",
                encoding="utf-8",
            )
            phases, errs = load_phases(phases_dir=p_dir)
            self.assertEqual(errs, [])
            self.assertEqual(len(phases), 2)
            self.assertEqual(phases[0].checked_items, 2)
            self.assertEqual(phases[0].unchecked_items, 1)
            self.assertEqual(phases[0].total_items, 3)
            table = format_phases_table(phases)
            self.assertIn("`phase-02`", table)
            self.assertIn("2/3", table)

    def test_phases_invalid_status_and_unknown_dependency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_dir = Path(tmp)
            (p_dir / "01-bad.md").write_text(
                "---\n"
                "id: phase-01\n"
                "number: 1\n"
                "title: Bad Phase\n"
                "slug: bad\n"
                "status: unknown_state\n"
                "depends_on: [phase-99]\n"
                "outputs: []\n"
                "---\n",
                encoding="utf-8",
            )
            _, errs = load_phases(phases_dir=p_dir)
            self.assertTrue(any("invalid status" in e for e in errs))

            (p_dir / "01-bad.md").write_text(
                "---\n"
                "id: phase-01\n"
                "number: 1\n"
                "title: Missing Dep\n"
                "slug: missing-dep\n"
                "status: planned\n"
                "depends_on: [phase-99]\n"
                "outputs: []\n"
                "---\n",
                encoding="utf-8",
            )
            _, errs2 = load_phases(phases_dir=p_dir)
            self.assertTrue(any("unknown depends_on" in e for e in errs2))

    def test_skills_validation_with_temp_fixtures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skills_root = Path(tmp)
            good_dir = skills_root / "colonel-rubber-duck"
            good_dir.mkdir()
            (good_dir / "SKILL.md").write_text(
                "---\n"
                "name: colonel-rubber-duck\n"
                "description: Guides Socratic architecture rubber-ducking when decisions "
                "are open.\n"
                "---\n\n"
                "# Colonel Rubber Duck\n",
                encoding="utf-8",
            )
            skills, errs = validate_skills_dir(skills_dir=skills_root)
            self.assertEqual(errs, [])
            self.assertEqual(len(skills), 1)
            self.assertEqual(skills[0].name, "colonel-rubber-duck")

            # Add broken skill (folder mismatch + invalid chars + >500 lines)
            bad_dir = skills_root / "bad-skill"
            bad_dir.mkdir()
            bad_md = bad_dir / "SKILL.md"
            bad_md.write_text(
                "---\n"
                "name: Bad_Name\n"
                "description: " + ("x" * 1050) + "\n"
                "---\n"
                + ("line\n" * 505),
                encoding="utf-8",
            )
            info, bad_errs = validate_skill_file(bad_md)
            self.assertIsNone(info)
            self.assertTrue(any("^[a-z0-9-]+$" in e for e in bad_errs))
            self.assertTrue(any("does not match parent folder" in e for e in bad_errs))
            self.assertTrue(any("1024" in e for e in bad_errs))
            self.assertTrue(any("500-line" in e for e in bad_errs))

    def test_repo_phases_and_skills_if_present(self) -> None:
        root = find_repo_root()
        if (root / "docs" / "phases").is_dir():
            _, p_errs = load_phases(repo_root=root)
            self.assertEqual(p_errs, [])
        if (root / ".agents" / "skills").is_dir():
            _, s_errs = validate_skills_dir(repo_root=root)
            self.assertEqual(s_errs, [])


if __name__ == "__main__":
    unittest.main()
