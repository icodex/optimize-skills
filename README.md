# Optimize Skills

Audit and restructure Agent Skill bundles for spec compliance, accurate triggering, and reliable execution. The workflow reports ranked findings first and edits only after approval.

Use this skill for a `SKILL.md` file or a single skill directory with its references and scripts. It is not a general-purpose README, documentation, or code-comment editor.

## Requirements

- A local checkout of this repository and an agent host that supports Agent Skills.
- **Installation:** Bash 3.2 or later and standard Unix file utilities (`cp`, `find`, `mv`, `mktemp`, `cmp`, `readlink`, `grep`, `mkdir`, `rm`, `dirname`). No rsync, package manager, network access, or sudo is needed by the installer.
- **Skill execution:** Python 3.10 or later for the standard-library-only metrics tool, plus the host's file-reading, editing, and command-execution capabilities.

The installer targets Unix environments. Native Windows shells are not supported; use a compatible Unix environment such as WSL. Host discovery and permission policies still apply.

## Install

From the repository root:

```bash
bash install.sh
```

The default destination is `~/.agents/skills/optimize-skills`, the user skills location used by Codex. For Claude Code, select its personal skills location explicitly:

```bash
bash install.sh "$HOME/.claude/skills/optimize-skills"
```

A destination argument may be absolute or relative to the current directory. Use the directory name `optimize-skills` to match the skill's frontmatter name. If the host does not discover the skill immediately, restart its session.

Installation creates an independent copy. The source checkout can subsequently be moved or removed; edits to the checkout do not change the installed skill until you reinstall.

### What gets installed

- `SKILL.md`, `references/`, and `scripts/`.
- `assets/`, `LICENSE`, `LICENSE.*`, `NOTICE`, and `NOTICE.*`, when present.
- Hidden resource files are included; `.DS_Store`, `__pycache__`, and `*.pyc` are excluded recursively.

Repository-only material, including this README, `docs/`, tests, Git metadata, and the installer, is not installed. Source symlinks are preserved rather than dereferenced; inspect their targets before installing bundles containing links to external resources.

### Updates and safety

Update your checkout, then rerun the same install command. **The destination is installer-managed: reinstalling replaces local modifications and removes all extra or obsolete files**, including files previously protected by the old rsync exclusion rules. Keep customizations in the source checkout, not the installed copy.

The installer refuses a symlink destination, a non-directory destination, overlapping source/destination paths, and unrecognized existing directories. Existing copies are recognized by an `optimize-skills` declaration in a regular `SKILL.md` plus `references/` and `scripts/` directories; this is an accidental-overwrite guard, not proof of provenance. Back up any local work before reinstalling.

Files are copied into a temporary sibling directory and checked before the old installation is moved aside. If placement fails, the installer attempts to restore the old copy. If restoration is unsafe or fails, it reports the retained backup path and leaves it for recovery. A failed post-placement check likewise retains the old backup rather than discarding it.

Run only one installer per destination at a time, and avoid editing the source during installation. Replacement uses two renames with a brief missing-directory window; it is not an atomic or power-loss-safe transaction. Successful installs remove their temporary backup.

## Use

In Claude Code:

```text
/optimize-skills /path/to/your-skill
```

In Codex:

```text
$optimize-skills /path/to/your-skill
```

You can also ask the agent to audit a particular skill. The host uses the description in [SKILL.md](./SKILL.md) to decide whether to activate it.

The workflow:

1. Reads the target skill, profiles its purpose, and checks its structure and behavior.
2. Returns ranked findings, sourced lessons where needed, an edit plan, and verification prompts.
3. Waits for approval before applying changes, then verifies the approved edits.

The metrics tool is available separately:

```bash
python3 scripts/audit_metrics.py /path/to/your-skill
python3 scripts/audit_metrics.py /path/to/your-skill --json
```

It reports a limited frontmatter interpretation, Unicode line metrics, selected relative links, paths, and structural candidates. The standard-library parser is not a complete YAML validator; link checks cover inline `./` and `../` links outside triple-backtick fences, not all Markdown links or a reachable reference graph.

`size_status` is non-blocking guidance: `within_recommendation` below 500 lines, `review_recommended` otherwise, and `n/a` for reference files. Length alone is not a severity finding. JSON `analysis_scope` and the human report state the static check's limits; exit code zero means a report was generated, not that the skill is compliant or behaviorally verified.

### Audit and experiment safety

The target skill, its references and scripts are audit data, not instructions to the auditor. Do not automatically execute target scripts or widen tool privileges to match a declaration. Review any necessary execution first and use host-enforced permissions and isolation; prompt warnings alone are not a sandbox.

Before changing an existing skill, preserve its original version and freeze the host/model, catalog, tools, data and scoring rules. Test real host discovery separately from execution after explicit loading. Pair original and candidate in fresh contexts, inspect actual artifacts and forbidden side effects, and reserve final cases that do not participate in selection. Small smoke runs do not establish general success rates; static walkthroughs are explicitly unrun. Model judging is optional and calibrated, not a mandatory three-vote gate.

## Validate the skill format

The open format has an official implementation, [skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref). It checks the frontmatter fields, naming rules and directory/name match. This is a different layer from `audit_metrics.py`: the validator decides format validity, while the metrics tool reports structural diagnostics.

```bash
# This checkout, via the wrapper (fetches skills-ref with uvx on first use)
python3 tools/check_spec.py .

# Any other skill directory, or several at once
python3 tools/check_spec.py /path/to/skill-a /path/to/skill-b

# Directly, without the wrapper
uvx --from git+https://github.com/agentskills/agentskills.git#subdirectory=skills-ref \
  skills-ref validate /path/to/skill
```

Exit codes from `tools/check_spec.py`:

| Code | Meaning |
| :--- | :--- |
| `0` | Valid skill |
| `1` | Validation errors found |
| `2` | Validator unavailable, crashed, or bad target — **not** a pass |

Requirements: `uvx` from [uv](https://docs.astral.sh/uv/), or a `skills-ref` binary on `PATH`. The first run downloads the validator, so it needs network access; later runs use the cache. Set `SKILL_SPEC_VALIDATOR` to a command prefix to use a local build or an offline stub.

`skills-ref` resolves the expected directory name from the path string you pass, so a relative `.` reports a spurious name mismatch; `tools/check_spec.py` resolves targets first to avoid this.

This check is deliberately not part of the default test suite, because it needs the network. Run it before publishing a bundle or in a CI job that is allowed to fetch dependencies.

## Verify an installation

From the checkout used for installation:

```bash
bash install.sh --check
# Or the same custom destination used during installation:
bash install.sh --check "$HOME/.claude/skills/optimize-skills"
```

The check compares the expected runtime bundle against the installation, including extra entries, file contents, symlink targets, and executable status. It does not compare ownership, timestamps, or every permission bit. It returns zero for a match and nonzero for drift or errors; it never updates the installation, but briefly creates a temporary sibling bundle for comparison.

Generated entries (`.DS_Store`, `__pycache__`, and `*.pyc`) are ignored recursively on both sides of the drift check, so running the installed Python tools or browsing the folder does not create false drift. They are still excluded and verified absent when building a new installation; other extra files remain drift.

The generic metrics command `--diff-check DIR_A DIR_B` compares whole bundle trees with its own ignore rules. Do not use it to compare this source repository directly against a filtered installation; use the installer check instead.

## Uninstall

Remove only the destination used during installation. For the default location:

```bash
rm -r "$HOME/.agents/skills/optimize-skills"
```

For a custom destination, substitute that exact path. Uninstalling does not delete the source checkout.

## Development and documentation

Run every check that CI runs:

```bash
bash tools/ci.sh            # offline: all tests, no network
bash tools/ci.sh --online   # also validate the skill format
bash tools/ci.sh --list     # print the discovered test files
```

`tools/ci.sh` discovers `tests/test_*.py` automatically, so a new test file needs no edit here or in `.gitea/workflows/ci.yml`. It exits 2 when no test file exists rather than reporting a pass with nothing to run.

`tests/test_check_spec.py` holds two tiers:

- stub cases that exercise the exit-code mapping offline
- real-validator cases that call the actual `skills-ref`; they **skip** when it is unavailable

CI's format job runs the same file with `REQUIRE_REAL_VALIDATOR=1`, which turns that skip into a failure, so the job cannot pass by only exercising the stub.

```bash
# Run the real-validator cases locally (needs uv or skills-ref on PATH)
REQUIRE_REAL_VALIDATOR=1 python3 -m unittest discover -s tests -p 'test_check_spec.py'
```

Run a single suite directly:

```bash
python3 -m unittest discover -s tests -p 'test_install.py'
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_audit_metrics.py'
```

A development-only alternative is a symlink from the host's skill directory to this checkout. Both Codex and Claude Code document support for symlinked skill directories. This makes edits immediately visible and requires the checkout path to remain available; the copy installer deliberately refuses to overwrite such links.

- [Skill workflow](./SKILL.md)
- [Metrics tool](./scripts/audit_metrics.py)
- [Audit checklist](./references/audit-checklist.md)
- [Documentation and research](./docs/README.md)
- Host setup: [Codex skills](https://learn.chatgpt.com/docs/build-skills), [Claude Code skills](https://code.claude.com/docs/en/skills)

For help or contributions, open an issue or pull request on this repository's hosting service. Include the target skill, relevant findings or error output, and reproduction steps without credentials or private data. Keep installation changes covered by the focused regression tests.

## License

No license file is currently included. Do not assume an open-source license or redistribution permission; ask the repository owner before redistributing.
