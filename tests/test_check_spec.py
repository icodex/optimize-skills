"""Tests for tools/check_spec.py.

`CheckSpecTestCase` covers exit-code mapping offline through a stub.
`RealValidatorTestCase` exercises the actual agentskills.io validator; it skips
when that validator is unavailable, so offline runs report the skip instead of
pretending the real path was tested.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "check_spec.py"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))

from audit_metrics import audit_target  # noqa: E402
from check_spec import resolve_validator  # noqa: E402

# A user-supplied override means the stub path, not the real validator.
REAL_VALIDATOR = None if os.environ.get("SKILL_SPEC_VALIDATOR") else resolve_validator()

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


NO_REAL_VALIDATOR = "real skills-ref unavailable; install uv or put skills-ref on PATH"
REQUIRE_REAL = os.environ.get("REQUIRE_REAL_VALIDATOR") == "1"


@unittest.skipUnless(REQUIRE_REAL, "set REQUIRE_REAL_VALIDATOR=1 where the validator must exist")
class RealValidatorRequiredTestCase(unittest.TestCase):
    """Fails instead of skipping when CI claims the real validator is present."""

    def test_validator_is_available(self) -> None:
        self.assertIsNotNone(REAL_VALIDATOR, NO_REAL_VALIDATOR)


@unittest.skipUnless(REAL_VALIDATOR, NO_REAL_VALIDATOR)
class RealValidatorTestCase(unittest.TestCase):
    """Behaviours that only the real validator can prove.

    These assert the properties the wrapper relies on, not the validator's
    wording, so an upstream message change does not break them.
    """

    TIMEOUT = 180

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def skill(self, name: str, description: str, quoted: bool) -> Path:
        target = self.root / name
        target.mkdir()
        value = f'"{description}"' if quoted else description
        (target / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {value}\n---\n\nbody\n", encoding="utf-8"
        )
        return target

    def run_raw(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [*REAL_VALIDATOR, *args],
            capture_output=True,
            text=True,
            timeout=self.TIMEOUT,
        )

    def test_accepts_a_valid_skill(self) -> None:
        target = self.skill("valid-skill", "A description long enough to be meaningful.", True)
        proc = self.run_raw("validate", str(target))
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("Valid skill", proc.stdout)

    def test_rejects_invalid_frontmatter(self) -> None:
        target = self.root / "invalid-skill"
        target.mkdir()
        (target / "SKILL.md").write_text(
            '---\nname: Invalid_Name\ndescription: ""\n---\n\nbody\n', encoding="utf-8"
        )
        proc = self.run_raw("validate", str(target))
        self.assertEqual(1, proc.returncode, proc.stdout + proc.stderr)
        combined = (proc.stdout + proc.stderr).lower()
        self.assertIn("name", combined)
        self.assertIn("description", combined)

    def test_wrapper_validates_a_relative_dot_target(self) -> None:
        # skills-ref derives the expected directory name from the path string, so
        # "." previously produced a spurious name mismatch. The wrapper resolves it.
        target = self.skill("dot-target", "A description long enough to be meaningful.", True)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("SKILL_SPEC_VALIDATOR", None)
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "."],
            capture_output=True,
            text=True,
            env=env,
            cwd=target,
            timeout=self.TIMEOUT,
        )
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)

    def test_unquoted_hash_truncation_matches_the_local_checker(self) -> None:
        """The real YAML loader and audit_metrics must agree on the truncation."""
        description = "Use only for a single #RRGGBB color, not advice."
        expected_full = description
        expected_truncated = "Use only for a single"

        quoted = self.skill("quoted-skill", description, quoted=True)
        unquoted = self.skill("unquoted-skill", description, quoted=False)

        for target, expected in ((quoted, expected_full), (unquoted, expected_truncated)):
            proc = self.run_raw("read-properties", str(target))
            self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
            self.assertEqual(expected, json.loads(proc.stdout)["description"])

            report = audit_target(str(target))
            warnings = [
                w for w in report["frontmatter"]["warnings"]
                if w.startswith("frontmatter_inline_comment")
            ]
            if expected == expected_truncated:
                self.assertEqual(1, len(warnings), warnings)
                self.assertIn(expected_truncated, warnings[0])
            else:
                self.assertEqual([], warnings)


if __name__ == "__main__":
    unittest.main()
