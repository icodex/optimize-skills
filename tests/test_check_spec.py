"""Offline tests for tools/check_spec.py exit-code mapping.

The real validator needs the network, so these use a stub via
SKILL_SPEC_VALIDATOR; the fetch path is exercised only when explicitly run.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "check_spec.py"

STUB = textwrap.dedent(
    """
    import pathlib, sys

    if "validate" not in sys.argv:
        sys.exit(9)
    target = pathlib.Path(sys.argv[-1])
    text = (target / "SKILL.md").read_text(encoding="utf-8")
    if "BAD_NAME" in text:
        print(f"Validation failed for {target}:")
        print("  - Skill name 'Bad_Name' must be lowercase")
        sys.exit(1)
    if "CRASH" in text:
        sys.exit(3)
    print(f"Valid skill: {target}")
    """
)


class CheckSpecTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.stub = self.root / "stub.py"
        self.stub.write_text(STUB, encoding="utf-8")

    def run_check(self, *targets: str) -> subprocess.CompletedProcess:
        env = dict(
            os.environ,
            SKILL_SPEC_VALIDATOR=f"{sys.executable} {self.stub}",
            PYTHONDONTWRITEBYTECODE="1",
        )
        return subprocess.run(
            [sys.executable, str(SCRIPT), *targets],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )

    def skill(self, name: str, body: str) -> Path:
        target = self.root / name
        target.mkdir()
        (target / "SKILL.md").write_text(body, encoding="utf-8")
        return target

    def test_valid_skill_exits_zero(self) -> None:
        target = self.skill("good-skill", "---\nname: good-skill\n---\n")
        proc = self.run_check(str(target))
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("Valid skill:", proc.stdout)

    def test_validation_error_exits_one(self) -> None:
        target = self.skill("bad-skill", "---\nname: BAD_NAME\n---\n")
        proc = self.run_check(str(target))
        self.assertEqual(1, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("must be lowercase", proc.stdout)

    def test_relative_dot_target_resolves_to_its_directory(self) -> None:
        self.skill("good-skill", "---\nname: good-skill\n---\n")
        env = dict(
            os.environ,
            SKILL_SPEC_VALIDATOR=f"{sys.executable} {self.stub}",
            PYTHONDONTWRITEBYTECODE="1",
        )
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "."],
            capture_output=True,
            text=True,
            env=env,
            cwd=self.root / "good-skill",
            timeout=60,
        )
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("good-skill", proc.stdout)

    def test_missing_directory_is_unavailable_not_invalid(self) -> None:
        proc = self.run_check(str(self.root / "absent"))
        self.assertEqual(2, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("not a skill directory", proc.stderr)

    def test_directory_without_skill_md_is_unavailable(self) -> None:
        empty = self.root / "empty-skill"
        empty.mkdir()
        proc = self.run_check(str(empty))
        self.assertEqual(2, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("no SKILL.md", proc.stderr)

    def test_validator_crash_is_not_a_pass(self) -> None:
        target = self.skill("crash-skill", "---\nname: CRASH\n---\n")
        proc = self.run_check(str(target))
        self.assertEqual(2, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("not a validation verdict", proc.stderr)

    def test_invalid_beats_unavailable_across_targets(self) -> None:
        bad = self.skill("bad-skill", "---\nname: BAD_NAME\n---\n")
        proc = self.run_check(str(self.root / "absent"), str(bad))
        self.assertEqual(1, proc.returncode, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
