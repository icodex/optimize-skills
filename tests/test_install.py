"""Run the real installer in disposable checkouts, never against user skills."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
BASH = "/bin/bash"


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="skill install ")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.repo = self.base / "source checkout" / "optimize-skills"
        self.repo.mkdir(parents=True)
        for name in ("install.sh", "SKILL.md", "references", "scripts"):
            src, dst = ROOT / name, self.repo / name
            if src.is_dir():
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            else:
                shutil.copy2(src, dst)
        self.home = self.base / "home directory"
        self.home.mkdir()
        self.dest = self.home / ".agents" / "skills" / "optimize-skills"
        self.bin = self.base / "bin"
        self.bin.mkdir()
        # An allowlisted PATH proves installation needs no rsync or Python command.
        for name in ("cp", "find", "mv", "mktemp", "cmp", "readlink", "grep", "mkdir", "rm", "dirname"):
            (self.bin / name).symlink_to(shutil.which(name))
        self.env = dict(os.environ, HOME=str(self.home), PATH=str(self.bin))

    def run_install(self, *args, success=True):
        result = subprocess.run(
            [BASH, str(self.repo / "install.sh"), *map(str, args)],
            cwd=self.base, env=self.env, capture_output=True, text=True, timeout=5,
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def inject(self, command, script):
        path = self.bin / command
        path.unlink()
        path.write_text("#!/bin/bash\n" + script)
        path.chmod(0o755)

    def assert_clean(self):
        self.assertEqual(list(self.dest.parent.glob(".optimize-skills.*")), [])

    def test_default_install_check_and_repeat_without_rsync(self):
        self.run_install()
        self.assertEqual({p.name for p in self.dest.iterdir()}, {"SKILL.md", "references", "scripts"})
        self.assertEqual((self.dest / "SKILL.md").read_bytes(), (self.repo / "SKILL.md").read_bytes())
        self.assertIn("identical:", self.run_install("--check").stdout)
        self.run_install()
        self.run_install("--check")
        self.assert_clean()

    def test_check_ignores_generated_entries_but_detects_real_drift(self):
        self.run_install()
        for root in (self.repo, self.dest):
            for parent in (root, root / "scripts", root / "references"):
                (parent / ".DS_Store").write_bytes(b"finder metadata")
                (parent / "temporary.pyc").write_bytes(b"bytecode")
                cache = parent / "__pycache__"
                cache.mkdir()
                (cache / "cached.pyc").write_bytes(b"bytecode")
        self.assertIn("identical:", self.run_install("--check").stdout)
        self.assertTrue((self.dest / ".DS_Store").exists())
        extra = self.dest / "scripts" / "extra.txt"
        extra.write_text("real extra resource")
        self.run_install("--check", success=False)
        extra.unlink()
        script = self.dest / "scripts" / "audit_metrics.py"
        script.write_bytes(script.read_bytes() + b"\n# local change\n")
        self.run_install("--check", success=False)
        self.run_install()
        self.run_install("--check")
        for path in self.dest.rglob("*"):
            self.assertNotIn(path.name, {".DS_Store", "__pycache__"})
            self.assertNotEqual(path.suffix, ".pyc")
        self.assert_clean()

    def test_cache_filter_failure_preserves_old_install(self):
        self.run_install()
        sentinel = self.dest / "local edit"
        sentinel.write_text("preserve on packaging error")
        (self.repo / "scripts" / "generated.pyc").write_bytes(b"cache")
        # Simulate a successful command that failed to remove generated entries.
        self.inject("find", "exit 0\n")
        result = self.run_install(success=False)
        self.assertIn("runtime entry differs: scripts", result.stderr)
        self.assertEqual(sentinel.read_text(), "preserve on packaging error")
        self.assertFalse((self.dest / "scripts" / "generated.pyc").exists())
        self.assert_clean()

    def test_payload_hidden_resources_links_permissions_and_exclusions(self):
        for name in ("README.md", "install-only.txt"):
            (self.repo / name).write_text("not runtime")
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "research.md").write_text("not runtime")
        scripts = self.repo / "scripts"
        (scripts / "__pycache__").mkdir()
        (scripts / "__pycache__" / "cache.pyc").write_bytes(b"cache")
        (scripts / "unused.pyc").write_bytes(b"cache")
        (scripts / ".DS_Store").write_bytes(b"cache")
        hidden = scripts / ".hidden executable"
        hidden.write_text("#!/bin/sh\nexit 0\n")
        hidden.chmod(0o755)
        (scripts / "link").symlink_to(".hidden executable")
        (scripts / "dangling").symlink_to("missing")
        (scripts / "empty").mkdir()
        (self.repo / "assets").mkdir()
        (self.repo / "assets" / ".template").write_text("template")
        (self.repo / "LICENSE.txt").write_text("fixture license")
        (self.repo / "NOTICE").write_text("fixture notice")
        self.run_install()
        self.assertEqual({p.name for p in self.dest.iterdir()}, {"SKILL.md", "references", "scripts", "assets", "LICENSE.txt", "NOTICE"})
        self.assertEqual((self.dest / "assets" / ".template").read_text(), "template")
        self.assertEqual((self.dest / "LICENSE.txt").read_text(), "fixture license")
        installed = self.dest / "scripts"
        self.assertTrue(os.access(installed / hidden.name, os.X_OK))
        self.assertEqual(os.readlink(installed / "link"), hidden.name)
        self.assertEqual(os.readlink(installed / "dangling"), "missing")
        self.assertTrue((installed / "empty").is_dir())
        for name in ("__pycache__", "unused.pyc", ".DS_Store"):
            self.assertFalse((installed / name).exists())
        self.run_install("--check")
        (installed / hidden.name).chmod(0o644)
        self.run_install("--check", success=False)
        self.run_install()
        (installed / "link").unlink()
        (installed / "link").symlink_to("another")
        self.run_install("--check", success=False)

    def test_update_cleans_stale_files_and_changes(self):
        obsolete = self.repo / "references" / "obsolete.md"
        obsolete.write_text("old")
        self.run_install()
        obsolete.unlink()
        (self.repo / "references" / "new.md").write_text("new")
        (self.dest / "SKILL.md").write_text((self.dest / "SKILL.md").read_text() + "\nlocal edit\n")
        (self.dest / "README.md").write_text("previously protected")
        (self.dest / "docs").mkdir()
        (self.dest / "docs" / "extra.md").write_text("extra")
        self.run_install("--check", success=False)
        self.run_install()
        self.assertFalse((self.dest / "references" / "obsolete.md").exists())
        self.assertFalse((self.dest / "README.md").exists())
        self.assertFalse((self.dest / "docs").exists())
        self.assertEqual((self.dest / "references" / "new.md").read_text(), "new")
        self.run_install("--check")
        self.assert_clean()

    def test_custom_relative_destination_and_parent_symlink(self):
        target = self.base / "custom parent"
        target.mkdir()
        alias = self.base / "alias"
        alias.symlink_to(target, target_is_directory=True)
        dest = Path("alias") / "nested" / "optimize-skills"
        self.run_install(dest)
        self.run_install("--check", dest)
        self.assertTrue((target / "nested" / "optimize-skills" / "SKILL.md").is_file())

    def test_rejects_source_overlap_even_through_parent_links(self):
        alias = self.base / "source alias"
        alias.symlink_to(self.repo, target_is_directory=True)
        for dest in (self.repo, self.repo / "nested" / "optimize-skills", self.repo.parent, alias / "nested" / "optimize-skills", self.repo / "missing" / ".." / "inside"):
            with self.subTest(dest=dest):
                self.run_install(dest, success=False)
        self.assertFalse((self.repo / "nested").exists())
        self.assertFalse((self.repo / "missing").exists())
        self.assertTrue((self.repo / "install.sh").is_file())

    def test_refuses_unknown_directory_files_and_symlinks(self):
        unknown = self.base / "unknown"
        unknown.mkdir()
        sentinel = unknown / "keep"
        sentinel.write_text("private")
        regular = self.base / "file"
        regular.write_text("keep")
        link = self.base / "link"
        link.symlink_to(unknown, target_is_directory=True)
        dangling = self.base / "dangling"
        dangling.symlink_to(self.base / "missing")
        for dest in (unknown, regular, link, dangling, self.base / "empty"):
            if dest.name == "empty":
                dest.mkdir()
            with self.subTest(dest=dest):
                self.run_install(dest, success=False)
        self.assertEqual(sentinel.read_text(), "private")
        self.assertEqual(regular.read_text(), "keep")
        self.assertTrue(link.is_symlink())
        self.assertTrue(dangling.is_symlink())

    def test_missing_install_invalid_args_and_help(self):
        self.run_install("--check", success=False)
        self.assertFalse(self.dest.parent.exists())
        for args in (("--invalid",), ("one", "two"), ("/",)):
            self.assertEqual(self.run_install(*args, success=False).returncode, 2 if args[0] != "/" else 1)
        self.assertIn("Usage:", self.run_install("--help").stdout)

    def test_copy_failure_preserves_old_install(self):
        self.run_install()
        before = (self.dest / "SKILL.md").read_bytes()
        self.inject("cp", 'exit 23\n')
        self.run_install(success=False)
        self.assertEqual((self.dest / "SKILL.md").read_bytes(), before)
        self.assert_clean()

    def test_missing_payload_preserves_old_install(self):
        self.run_install()
        shutil.rmtree(self.repo / "references")
        self.run_install(success=False)
        self.assertTrue((self.dest / "references" / "audit-checklist.md").is_file())
        self.assert_clean()

    def test_placement_failure_restores_old_install(self):
        self.run_install()
        sentinel = self.dest / "local edit"
        sentinel.write_text("keep on failure")
        mv = shutil.which("mv")
        self.inject("mv", f'case "$1" in */new) exit 24 ;; esac\nexec "{mv}" "$@"\n')
        result = self.run_install(success=False)
        self.assertIn("restored:", result.stderr)
        self.assertEqual(sentinel.read_text(), "keep on failure")
        self.assert_clean()

    def test_failed_restore_retains_recoverable_backup(self):
        self.run_install()
        (self.dest / "local edit").write_text("recover me")
        mv = shutil.which("mv")
        self.inject("mv", f'case "$1" in */new|*/old) exit 25 ;; esac\nexec "{mv}" "$@"\n')
        result = self.run_install(success=False)
        self.assertIn("previous installation retained", result.stderr)
        backups = list(self.dest.parent.glob(".optimize-skills.*/old"))
        self.assertEqual(len(backups), 1)
        self.assertIn(str(backups[0]), result.stderr)
        self.assertEqual((backups[0] / "local edit").read_text(), "recover me")
        self.assertFalse(self.dest.exists())

    def test_generic_diff_check_still_detects_docs_drift(self):
        left, right = self.base / "left", self.base / "right"
        for root in (left, right):
            (root / "docs").mkdir(parents=True)
        (left / "docs" / "important.md").write_text("resource")
        result = subprocess.run(
            [os.sys.executable, str(ROOT / "scripts" / "audit_metrics.py"), "--diff-check", str(left), str(right)],
            capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("only_in_a: docs/important.md", result.stdout)

    def test_readme_relative_links(self):
        text = (ROOT / "README.md").read_text()
        for target in re.findall(r"\[[^\]]*\]\((\./[^)#]+)(?:#[^)]*)?\)", text):
            self.assertTrue((ROOT / target).exists(), target)


if __name__ == "__main__":
    unittest.main()
