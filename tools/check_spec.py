#!/usr/bin/env python3
"""Validate an Agent Skill against the open format with the official skills-ref tool.

Exit codes: 0 valid, 1 validation errors, 2 validator unavailable or usage error.
A missing validator is reported, never treated as a pass.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILLS_REF_SOURCE = (
    "git+https://github.com/agentskills/agentskills.git#subdirectory=skills-ref"
)
ENV_OVERRIDE = "SKILL_SPEC_VALIDATOR"
DEFAULT_TIMEOUT = 180
EXIT_VALID = 0
EXIT_INVALID = 1
EXIT_UNAVAILABLE = 2


def resolve_validator() -> list[str] | None:
    """Return the command prefix that runs skills-ref, or None when unavailable.

    SKILL_SPEC_VALIDATOR overrides discovery (a command prefix such as
    "python3 /path/to/stub.py"); tests use it to stay offline.
    """
    override = os.environ.get(ENV_OVERRIDE)
    if override:
        return override.split()
    direct = shutil.which("skills-ref")
    if direct:
        return [direct]
    uvx = shutil.which("uvx")
    if uvx:
        return [uvx, "--from", SKILLS_REF_SOURCE, "skills-ref"]
    return None


def validate(target: Path, command: list[str], timeout: int) -> int:
    """Run one validation and map its outcome onto this tool's exit codes.

    Targets are resolved first: skills-ref derives the expected directory name
    from the path string, so a relative path such as "." compares against an
    empty name and reports a spurious mismatch.
    """
    target = target.resolve()
    if not target.is_dir():
        print(f"error: not a skill directory: {target}", file=sys.stderr)
        return EXIT_UNAVAILABLE
    if not (target / "SKILL.md").is_file():
        print(f"error: no SKILL.md in {target}", file=sys.stderr)
        return EXIT_UNAVAILABLE

    try:
        proc = subprocess.run(
            [*command, "validate", str(target)],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        print(f"error: validator timed out after {timeout}s: {target}", file=sys.stderr)
        return EXIT_UNAVAILABLE
    except OSError as exc:
        print(f"error: cannot run validator: {exc}", file=sys.stderr)
        return EXIT_UNAVAILABLE

    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    if proc.returncode == EXIT_VALID:
        return EXIT_VALID
    if proc.returncode == EXIT_INVALID:
        return EXIT_INVALID
    print(
        f"error: validator exited {proc.returncode} for {target}; "
        "this is not a validation verdict",
        file=sys.stderr,
    )
    return EXIT_UNAVAILABLE


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate Agent Skills with the official agentskills.io skills-ref tool."
    )
    parser.add_argument(
        "targets",
        nargs="*",
        default=["."],
        help="Skill directories to validate (default: current directory)",
    )
    parser.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT, help="Per-target timeout in seconds"
    )
    args = parser.parse_args()

    command = resolve_validator()
    if command is None:
        print(
            "error: skills-ref not found. Install it with:\n"
            f"  uvx --from {SKILLS_REF_SOURCE} skills-ref validate <skill-dir>\n"
            "or install uv (https://docs.astral.sh/uv/) so this script can fetch it.",
            file=sys.stderr,
        )
        return EXIT_UNAVAILABLE

    outcomes = [validate(Path(t), command, args.timeout) for t in args.targets]
    if EXIT_INVALID in outcomes:
        return EXIT_INVALID
    if EXIT_UNAVAILABLE in outcomes:
        return EXIT_UNAVAILABLE
    return EXIT_VALID


if __name__ == "__main__":
    sys.exit(main())
