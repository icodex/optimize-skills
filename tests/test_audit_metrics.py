"""Deterministic unit tests for scripts/audit_metrics.py consumer-visible contracts."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from audit_metrics import audit_target  # noqa: E402

VALID_FRONTMATTER = (
    "---\n"
    "name: sample-skill\n"
    "description: A sample skill for isolated metrics tests.\n"
    "---\n"
    "\n"
)


class AuditMetricsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _skill(self, name: str = "sample-skill") -> Path:
        skill = self.root / name
        skill.mkdir()
        return skill

    def _write_skill(
        self,
        body: str,
        frontmatter: str = VALID_FRONTMATTER,
        name: str = "sample-skill",
    ) -> Path:
        skill = self._skill(name)
        (skill / "SKILL.md").write_text(frontmatter + body, encoding="utf-8")
        return skill

    def test_size_boundaries_never_blocker_or_concern(self) -> None:
        cases = (
            (300, "within_recommendation"),
            (301, "within_recommendation"),
            (499, "within_recommendation"),
            (500, "review_recommended"),
            (501, "review_recommended"),
        )
        for total, expected in cases:
            skill = self.root / f"sample-{total}"
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                "\n".join(f"line {i}" for i in range(total)), encoding="utf-8"
            )
            with self.subTest(total=total):
                report = audit_target(str(skill))
                pm = report["primary_metrics"]
                self.assertEqual(total, pm["total_lines"])
                self.assertEqual(expected, pm["size_status"])
                self.assertNotIn(
                    pm["size_status"], {"blocker", "concern"}, "size must stay diagnostic"
                )

    def test_reference_size_is_na_even_past_500_lines(self) -> None:
        skill = self._skill()
        (skill / "SKILL.md").write_text(VALID_FRONTMATTER, encoding="utf-8")
        refs = skill / "references"
        refs.mkdir()
        (refs / "guide.md").write_text(
            "\n".join(f"row {i}" for i in range(501)), encoding="utf-8"
        )
        report = audit_target(str(skill))
        self.assertEqual("n/a", report["reference_metrics"][0]["size_status"])

    def test_custom_yaml_block_scope_reported_without_false_certification(self) -> None:
        custom = (
            "---\n"
            "name: sample-skill\n"
            "description: A sample skill for isolated metrics tests.\n"
            "metadata:\n"
            "  key: value\n"
            "  nested:\n"
            "    deep: 1\n"
            "---\n"
            "\n"
            "# Body\n"
        )
        skill = self._write_skill("", frontmatter=custom)
        report = audit_target(str(skill))
        scope = report["analysis_scope"]
        self.assertIn("limited YAML subset", scope["frontmatter"])
        self.assertIn("not full YAML validation", scope["frontmatter"])
        self.assertEqual(
            [], report["frontmatter"]["errors"], "unsupported syntax must not be misreported"
        )

    def test_plain_reference_links_ignored_but_checked_missing_path_found(self) -> None:
        skill = self._skill()
        (skill / "SKILL.md").write_text(
            VALID_FRONTMATTER
            + "# Usage\n"
            + "[guide](references/guide.md)\n"
            + "```md\n"
            + "[fenced](./real-not-found.md)\n"
            + "```\n",
            encoding="utf-8",
        )
        refs = skill / "references"
        refs.mkdir()
        (refs / "guide.md").write_text(
            "# Guide\n"
            "[plain](references/guide.md)\n"
            "[missing](../missing.md)\n"
            "\n"
            "```md\n"
            "[fenced](./fake.md)\n"
            "```\n",
            encoding="utf-8",
        )

        report = audit_target(str(skill))

        self.assertEqual([], report["primary_metrics"]["rel_links"])
        ref_links = report["reference_metrics"][0]["rel_links"]
        self.assertEqual(["../missing.md"], [link["target"] for link in ref_links])
        self.assertEqual([False], [link["exists"] for link in ref_links])
        self.assertEqual(
            [], [link for link in report["primary_metrics"]["dead_links"]],
        )
        ref_dead = report["reference_metrics"][0]["dead_links"]
        self.assertEqual(["../missing.md"], [link["target"] for link in ref_dead])
        self.assertEqual(
            [{"file": "references/guide.md", "line": 3, "target": "../missing.md"}],
            report["deep_nesting"],
        )
        scope = report["analysis_scope"]
        self.assertIn("not a proven reachability graph", scope["deep_nesting"])

    def test_malformed_frontmatter_reported(self) -> None:
        unclosed = self._skill("unclosed")
        (unclosed / "SKILL.md").write_text(
            "---\nname: sample-skill\n", encoding="utf-8"
        )
        report = audit_target(str(unclosed))
        self.assertFalse(report["frontmatter"]["present"])
        self.assertEqual(
            ["unclosed_frontmatter"],
            [error.split(":", 1)[0] for error in report["frontmatter"]["errors"]],
        )

        missing = self._skill("missing")
        (missing / "SKILL.md").write_text("# No frontmatter\n", encoding="utf-8")
        report = audit_target(str(missing))
        self.assertFalse(report["frontmatter"]["present"])
        self.assertEqual(
            ["missing_frontmatter"],
            [error.split(":", 1)[0] for error in report["frontmatter"]["errors"]],
        )

    def test_allowed_tools_is_portability_warning_not_execution_error(self) -> None:
        frontmatter = (
            "---\n"
            "name: sample-skill\n"
            "description: A sample skill for isolated metrics tests.\n"
            "allowed_tools: bash rg\n"
            "---\n"
            "\n"
        )
        skill = self._write_skill("# Body\n", frontmatter=frontmatter)
        report = audit_target(str(skill))
        fm = report["frontmatter"]
        self.assertEqual([], fm["errors"])
        self.assertTrue(
            any(w.startswith("allowed_tools_portability") for w in fm["warnings"]),
            fm["warnings"],
        )
        self.assertEqual(["bash", "rg"], fm["tools_declared"])

    def test_unquoted_hash_comment_truncation_is_reported(self) -> None:
        frontmatter = (
            "---\n"
            "name: sample-skill\n"
            "description: Use only for a single #RRGGBB color, not advice.\n"
            "---\n"
            "\n"
        )
        report = audit_target(str(self._write_skill("# Body\n", frontmatter=frontmatter)))
        warnings = report["frontmatter"]["warnings"]
        self.assertEqual(1, len(warnings))
        self.assertIn("frontmatter_inline_comment", warnings[0])
        self.assertIn("'Use only for a single'", warnings[0])
        self.assertEqual(21, report["frontmatter"]["fields"]["description_chars"])

        quoted = frontmatter.replace(
            "description: Use only", "description: \"Use only"
        ).replace("not advice.", "not advice.\"")
        report = audit_target(str(self._write_skill("# Body\n", frontmatter=quoted, name="quoted")))
        self.assertEqual([], report["frontmatter"]["warnings"])

    def test_trailing_comments_do_not_leak_into_scalars_or_lists(self) -> None:
        frontmatter = (
            "---\n"
            "name: sample-skill\n"
            "description: \"A sample skill for isolated metrics tests.\"  # keep short\n"
            "allowed-tools: Read Grep  # preapproved\n"
            "license: MIT  # see LICENSE\n"
            "metadata:\n"
            "  tags: [audit, metrics]  # inline\n"
            "---\n"
            "\n"
        )
        report = audit_target(str(self._write_skill("# Body\n", frontmatter=frontmatter)))
        fm = report["frontmatter"]
        self.assertEqual([], fm["errors"])
        self.assertEqual(["Read", "Grep"], fm["tools_declared"])
        self.assertEqual([], fm["warnings"])

    def test_human_cli_zero_exit_with_findings_and_limitations(self) -> None:
        skill = self._write_skill(
            "\n".join(f"line {i}" for i in range(501)) + "\n[missing](./nope.md)\n"
        )
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "audit_metrics.py"), str(skill)],
            capture_output=True,
            text=True,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
        )
        self.assertEqual(0, proc.returncode)
        out = proc.stdout
        self.assertIn("Size guidance (non-blocking)", out)
        self.assertIn("## Analysis Scope", out)
        self.assertIn("limited YAML subset", out)
        self.assertIn("zero means the report was generated", out)
        self.assertIn("[DEAD_LINK", out)
        self.assertEqual("", proc.stderr)

    def test_json_cli_zero_exit_with_findings_and_scope(self) -> None:
        skill = self._write_skill(
            "\n".join(f"line {i}" for i in range(501)) + "\n[missing](./nope.md)\n"
        )
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "audit_metrics.py"),
                str(skill),
                "--json",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(0, proc.returncode)
        report = json.loads(proc.stdout)
        self.assertEqual("review_recommended", report["primary_metrics"]["size_status"])
        self.assertEqual(1, len(report["primary_metrics"]["dead_links"]))
        self.assertIn("static text analysis only", report["analysis_scope"]["runtime"])
        self.assertIn(
            "not that the target is clean", report["analysis_scope"]["exit_code"]
        )
        self.assertEqual("", proc.stderr)


if __name__ == "__main__":
    unittest.main()
