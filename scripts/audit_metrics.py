#!/usr/bin/env python3
"""Deterministic metrics, spec, link, path, and sync checker for Agent Skills."""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
from pathlib import Path
from typing import Any

IGNORE_NAMES = {".DS_Store", "__pycache__", ".git"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
REL_LINK_RE = re.compile(r"\[[^\]]*\]\(((?:\./|\.\./)[^)\s]+)\)")
ABS_PATH_RE = re.compile(r"(/Users/|/home/|/private/var/|[A-Za-z]:\\)")
BULLET_RE = re.compile(r"^\s*(?:[-*]|\d+\.)\s+")
EN_VAGUE_RE = re.compile(
    r"\b(?:reasonable|appropriate|as needed|if necessary|no obvious|properly|solid|concise|clean)\b",
    re.IGNORECASE,
)
CN_VAGUE_TERMS = ("无明显", "合理", "必要时", "简明", "适当", "尽量")
NON_SKILL_NAMES = {"README.md", "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE.md"}
# Text fields whose silent truncation changes discovery; tool lists are excluded
# because a trailing comment there leaves the tool list itself intact.
ROUTING_FIELDS = {"name", "description", "compatibility"}


def _is_ignored(path: Path) -> bool:
    return any(part in IGNORE_NAMES for part in path.parts)


def resolve_target(raw_target: str) -> tuple[Path, Path, list[str]]:
    """Resolve input path to (skill_root, primary_file, warnings). Exits 2 on invalid input."""
    target = Path(raw_target).expanduser().resolve()
    warnings: list[str] = []

    if not target.exists():
        print(f"error: target does not exist: {raw_target}", file=sys.stderr)
        sys.exit(2)

    if target.is_dir():
        skill_md = target / "SKILL.md"
        if skill_md.is_file():
            return target, skill_md, warnings
        child_skills = sorted(
            p.parent.name for p in target.glob("*/SKILL.md") if p.is_file()
        )
        if child_skills:
            print(
                "error: multi-skill parent directory; specify one skill: "
                + ", ".join(child_skills),
                file=sys.stderr,
            )
        else:
            print(f"error: no SKILL.md found in directory: {raw_target}", file=sys.stderr)
        sys.exit(2)

    if target.name in NON_SKILL_NAMES:
        warnings.append(f"non_skill_doc: '{target.name}' does not look like a skill file")
    return target.parent, target, warnings


def strip_scalar_comment(value: str) -> str:
    """Drop a YAML inline comment and surrounding quotes from one scalar value."""
    value = value.strip()
    if value[:1] in ("'", '"'):
        quote = value[0]
        end = value.find(quote, 1)
        if end != -1:
            return value[1:end]
        return value.strip("'\"")
    comment = re.search(r"\s#", value)
    return (value[: comment.start()] if comment else value).strip("'\"")


def parse_frontmatter(text: str) -> tuple[dict[str, Any] | None, int, list[str]]:
    """Parse leading YAML frontmatter with stdlib only. Returns (fields, end_line, errors)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, 0, ["missing_frontmatter: file must start with '---'"]

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None, 0, ["unclosed_frontmatter: missing closing '---'"]

    fm_lines = lines[1:end_idx]
    fields: dict[str, Any] = {}
    errors: list[str] = []
    i = 0

    while i < len(fm_lines):
        line = fm_lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        if ":" not in line or line.startswith((" ", "\t", "-")):
            i += 1
            continue

        key, raw_val = line.split(":", 1)
        key = key.strip()
        val = raw_val.strip()

        if val in (">", ">-", "|", "|-"):
            fold = val.startswith(">")
            block: list[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if nxt.strip() == "" or nxt.startswith((" ", "\t")):
                    block.append(nxt.strip() if fold else nxt.lstrip())
                    i += 1
                else:
                    break
            joined = " ".join(part for part in block if part) if fold else "\n".join(block)
            fields[key] = joined.strip()
            continue

        if val == "":
            items: list[str] = []
            submap: dict[str, str] = {}
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                nxt_strip = nxt.strip()
                if not nxt_strip:
                    i += 1
                    continue
                if nxt.startswith((" ", "\t")) or nxt_strip.startswith("- "):
                    if nxt_strip.startswith("- "):
                        items.append(strip_scalar_comment(nxt_strip[2:]))
                    elif ":" in nxt_strip:
                        sk, sv = nxt_strip.split(":", 1)
                        submap[sk.strip()] = strip_scalar_comment(sv)
                    i += 1
                else:
                    break
            fields[key] = items if items else (submap if submap else "")
            continue

        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            fields[key] = [strip_scalar_comment(x) for x in inner.split(",") if x.strip()]
        else:
            fields[key] = strip_scalar_comment(val)
        i += 1

    return fields, end_idx + 1, errors


def validate_frontmatter(
    fields: dict[str, Any] | None,
    base_errors: list[str],
    primary_file: Path,
    skill_root: Path,
) -> dict[str, Any]:
    """Validate frontmatter against agentskills.io specification."""
    errors = list(base_errors)
    warnings: list[str] = []
    tools_declared: list[str] = []

    if fields is None:
        return {
            "present": False,
            "fields": {},
            "errors": errors,
            "warnings": warnings,
            "tools_declared": tools_declared,
        }

    name = fields.get("name")
    if not isinstance(name, str) or not name:
        errors.append("missing_name: 'name' is required")
    else:
        if len(name) > 64:
            errors.append(f"name_too_long: {len(name)} chars (max 64)")
        if not NAME_RE.match(name):
            errors.append(
                f"invalid_name: '{name}' must match lowercase kebab-case ^[a-z0-9]+(-[a-z0-9]+)*$"
            )
        if primary_file.name == "SKILL.md" and name != skill_root.name:
            errors.append(
                f"name_dir_mismatch: name '{name}' != directory '{skill_root.name}'"
            )

    desc = fields.get("description")
    if not isinstance(desc, str) or not desc.strip():
        errors.append("missing_description: 'description' is required and non-empty")
    elif len(desc) > 1024:
        errors.append(f"description_too_long: {len(desc)} chars (max 1024)")

    compat = fields.get("compatibility")
    if isinstance(compat, str) and len(compat) > 500:
        errors.append(f"compatibility_too_long: {len(compat)} chars (max 500)")

    if "allowed_tools" in fields:
        warnings.append(
            "allowed_tools_portability: 'allowed_tools' is not the portable hyphenated "
            "'allowed-tools' key and support varies by host; use 'allowed-tools' instead. "
            "Declaring tools is a request, not proof that the host authorized them."
        )
        raw_legacy = fields["allowed_tools"]
        if isinstance(raw_legacy, list):
            tools_declared.extend(str(x) for x in raw_legacy)
        elif isinstance(raw_legacy, str):
            tools_declared.extend(raw_legacy.replace(",", " ").split())

    if "allowed-tools" in fields:
        raw_at = fields["allowed-tools"]
        if isinstance(raw_at, list):
            warnings.append(
                "allowed-tools_format: agentskills.io specifies a space-separated string rather than a list"
            )
            tools_declared.extend(str(x) for x in raw_at)
        elif isinstance(raw_at, str):
            tools_declared.extend(raw_at.replace(",", " ").split())

    return {
        "present": True,
        "fields": {
            "name": name,
            "description_chars": len(desc) if isinstance(desc, str) else 0,
            "has_allowed_tools": "allowed-tools" in fields,
            "has_legacy_allowed_tools": "allowed_tools" in fields,
        },
        "errors": errors,
        "warnings": warnings,
        "tools_declared": tools_declared,
    }


def analyze_markdown_file(path: Path, is_primary: bool, fm_end_line: int = 0) -> dict[str, Any]:
    """Compute Unicode line stats, link checks, abs paths, and candidates for one markdown file."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    non_empty_lens = [len(l) for l in lines if l.strip()]
    median_chars = int(statistics.median(non_empty_lens)) if non_empty_lens else 0
    max_chars = max(non_empty_lens) if non_empty_lens else 0
    ratio = round(max_chars / median_chars, 2) if median_chars else 0.0
    threshold = max(140, int(2.5 * median_chars)) if median_chars else 140

    indexed = sorted(
        ((len(l), idx + 1, l) for idx, l in enumerate(lines) if l.strip()),
        key=lambda x: (-x[0], x[1]),
    )
    top_5 = [
        {"line": ln, "chars": ch, "preview": txt[:90] + ("..." if len(txt) > 90 else "")}
        for ch, ln, txt in indexed[:5]
    ]

    density_spikes: list[dict[str, Any]] = []
    dead_links: list[dict[str, Any]] = []
    abs_paths: list[dict[str, Any]] = []
    compound_candidates: list[dict[str, Any]] = []
    vague_candidates: list[dict[str, Any]] = []
    rel_links: list[dict[str, Any]] = []

    in_fence = False
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or (is_primary and idx <= fm_end_line):
            continue

        if len(line) >= threshold:
            density_spikes.append(
                {
                    "line": idx,
                    "chars": len(line),
                    "preview": line[:90] + ("..." if len(line) > 90 else ""),
                }
            )

        for match in REL_LINK_RE.finditer(line):
            raw_link = match.group(1)
            rel_target = raw_link.split("#", 1)[0]
            resolved = (path.parent / rel_target).resolve()
            exists = resolved.exists()
            rel_links.append({"line": idx, "target": raw_link, "exists": exists})
            if not exists:
                dead_links.append({"line": idx, "target": raw_link})

        if ABS_PATH_RE.search(line):
            abs_paths.append({"line": idx, "text": line.strip()})

        if BULLET_RE.match(line) and (";" in line or "；" in line or len(line) >= threshold):
            compound_candidates.append(
                {
                    "line": idx,
                    "chars": len(line),
                    "preview": line.strip()[:90] + ("..." if len(line.strip()) > 90 else ""),
                }
            )

        hits = [m.group(0) for m in EN_VAGUE_RE.finditer(line)]
        hits.extend(term for term in CN_VAGUE_TERMS if term in line)
        if hits:
            vague_candidates.append({"line": idx, "terms": sorted(set(hits))})

    size_status = "n/a"
    if is_primary:
        total = len(lines)
        if total >= 500:
            size_status = "review_recommended"
        else:
            size_status = "within_recommendation"

    return {
        "file": str(path),
        "total_lines": len(lines),
        "non_empty_lines": len(non_empty_lens),
        "median_chars": median_chars,
        "max_chars": max_chars,
        "max_to_median_ratio": ratio,
        "density_threshold": threshold,
        "size_status": size_status,
        "top_5_longest": top_5,
        "density_spikes": density_spikes,
        "dead_links": dead_links,
        "rel_links": rel_links,
        "abs_paths": abs_paths,
        "compound_candidates": compound_candidates,
        "vague_candidates": vague_candidates,
    }


def list_bundle_files(skill_root: Path, subdir: str) -> list[str]:
    base = skill_root / subdir
    if not base.is_dir():
        return []
    out: list[str] = []
    for p in sorted(base.rglob("*")):
        if p.is_file() and not _is_ignored(p):
            out.append(str(p.relative_to(skill_root)))
    return out


def inline_comment_truncations(text: str) -> list[str]:
    """Report frontmatter plain scalars whose value is cut by an unquoted ' #' comment."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    out: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line.startswith((" ", "\t", "-")) or ":" not in line:
            continue
        key, raw_val = line.split(":", 1)
        val = raw_val.strip()
        if val[:1] in ("'", '"') or val in (">", ">-", "|", "|-", ""):
            continue
        comment = re.search(r"\s#", val)
        if comment and key.strip() in ROUTING_FIELDS:
            kept = val[: comment.start()].strip()
            out.append(
                f"frontmatter_inline_comment: '{key.strip()}' is an unquoted scalar; "
                f"YAML treats ' #' as a comment start, so the loaded value ends at "
                f"'{kept}'. Quote the value or escape the '#'."
            )
    return out


def audit_target(raw_target: str) -> dict[str, Any]:
    skill_root, primary_file, target_warnings = resolve_target(raw_target)
    primary_text = primary_file.read_text(encoding="utf-8")
    fm_fields, fm_end_line, fm_errors = parse_frontmatter(primary_text)
    fm_result = validate_frontmatter(fm_fields, fm_errors, primary_file, skill_root)
    fm_result["warnings"].extend(inline_comment_truncations(primary_text))

    ref_files = list_bundle_files(skill_root, "references")
    script_files = list_bundle_files(skill_root, "scripts")
    asset_files = list_bundle_files(skill_root, "assets")

    primary_metrics = analyze_markdown_file(primary_file, is_primary=True, fm_end_line=fm_end_line)
    ref_metrics: list[dict[str, Any]] = []
    deep_nesting: list[dict[str, Any]] = []

    for rel_ref in ref_files:
        ref_path = skill_root / rel_ref
        if ref_path.suffix.lower() == ".md":
            m = analyze_markdown_file(ref_path, is_primary=False)
            ref_metrics.append(m)
            for link in m["rel_links"]:
                target_clean = link["target"].split("#", 1)[0]
                if target_clean.endswith(".md"):
                    deep_nesting.append(
                        {"file": rel_ref, "line": link["line"], "target": link["target"]}
                    )

    analysis_scope = {
        "frontmatter": (
            "limited YAML subset parsed with stdlib heuristics; not full YAML validation"
        ),
        "links": (
            "inline ./ and ../ Markdown links only, outside triple-backtick fences; "
            "other link syntaxes are not checked"
        ),
        "deep_nesting": (
            "reference link candidates, not a proven reachability graph from SKILL.md"
        ),
        "runtime": "static text analysis only; no runtime behavior certification",
        "exit_code": "zero means the report was generated, not that the target is clean",
    }

    return {
        "target_root": str(skill_root),
        "primary_file": str(primary_file),
        "target_warnings": target_warnings,
        "analysis_scope": analysis_scope,
        "inventory": {
            "references": ref_files,
            "scripts": script_files,
            "assets": asset_files,
        },
        "frontmatter": fm_result,
        "primary_metrics": primary_metrics,
        "reference_metrics": ref_metrics,
        "deep_nesting": deep_nesting,
    }


def print_human_report(report: dict[str, Any]) -> None:
    inv = report["inventory"]
    pm = report["primary_metrics"]
    fm = report["frontmatter"]

    print(f"# Audit Metrics: {Path(report['primary_file']).name}")
    print(f"- Target root: `{report['target_root']}`")
    print(
        f"- Bundle files: references={len(inv['references'])}, "
        f"scripts={len(inv['scripts'])}, assets={len(inv['assets'])}"
    )
    if report["target_warnings"]:
        print(f"- Target warnings: {', '.join(report['target_warnings'])}")

    print("\n## Analysis Scope")
    for key, text in report["analysis_scope"].items():
        print(f"- {key}: {text}")

    print("\n## Frontmatter")
    print(f"- Errors: {len(fm['errors'])}")
    for err in fm["errors"]:
        print(f"  - [ERROR] {err}")
    for warn in fm["warnings"]:
        print(f"  - [WARN] {warn}")
    if fm["tools_declared"]:
        print(f"- Declared tools: {', '.join(fm['tools_declared'])}")

    def _print_file_block(label: str, m: dict[str, Any]) -> None:
        print(f"\n## File: {label}")
        print(
            f"- Lines: total={m['total_lines']}, non_empty={m['non_empty_lines']}, "
            f"size_status={m['size_status']}"
        )
        if m["size_status"] == "review_recommended":
            print(
                "- Size guidance (non-blocking): recommendation is under 500 lines; "
                "length alone is not an execution blocker"
            )
        elif m["size_status"] == "within_recommendation":
            print(
                "- Size guidance (non-blocking): within the under-500-line recommendation; "
                "this is a guideline, not a pass/fail certification"
            )
        print(
            f"- Unicode chars: median={m['median_chars']}, max={m['max_chars']}, "
            f"ratio={m['max_to_median_ratio']}x (spike >= {m['density_threshold']})"
        )
        print(
            f"- Issues: density_spikes={len(m['density_spikes'])}, "
            f"dead_links={len(m['dead_links'])}, abs_paths={len(m['abs_paths'])}"
        )
        for sp in m["density_spikes"]:
            print(f"  - [SPIKE L{sp['line']} ({sp['chars']} chars)] {sp['preview']}")
        for dl in m["dead_links"]:
            print(f"  - [DEAD_LINK L{dl['line']}] {dl['target']}")
        for ap in m["abs_paths"]:
            print(f"  - [ABS_PATH L{ap['line']}] {ap['text']}")
        print(
            f"- Candidates (LLM confirm): compound={len(m['compound_candidates'])}, "
            f"vague_predicates={len(m['vague_candidates'])}"
        )

    _print_file_block(Path(pm["file"]).name, pm)
    for rm in report["reference_metrics"]:
        _print_file_block(f"references/{Path(rm['file']).name}", rm)

    if report["deep_nesting"]:
        print(f"\n## Deep Nesting ({len(report['deep_nesting'])})")
        for dn in report["deep_nesting"]:
            print(f"  - {dn['file']}:{dn['line']} -> {dn['target']}")


def diff_check(raw_a: str, raw_b: str) -> int:
    path_a = Path(raw_a).expanduser()
    path_b = Path(raw_b).expanduser()

    for label, p in (("dir_a", path_a), ("dir_b", path_b)):
        if not p.exists():
            print(f"missing: {label} ({p})")
            return 2

    if path_a.is_symlink() or path_b.is_symlink() or os.path.samefile(path_a, path_b):
        print("symlink (same target)")
        return 0

    def _collect(root: Path) -> dict[str, bytes]:
        files: dict[str, bytes] = {}
        for p in sorted(root.rglob("*")):
            if p.is_file() and not _is_ignored(p.relative_to(root)):
                files[str(p.relative_to(root))] = p.read_bytes()
        return files

    files_a = _collect(path_a.resolve())
    files_b = _collect(path_b.resolve())

    only_a = sorted(set(files_a) - set(files_b))
    only_b = sorted(set(files_b) - set(files_a))
    modified = sorted(k for k in (set(files_a) & set(files_b)) if files_a[k] != files_b[k])

    if not only_a and not only_b and not modified:
        print("identical")
        return 0

    print("diverged")
    for k in only_a:
        print(f"  only_in_a: {k}")
    for k in only_b:
        print(f"  only_in_b: {k}")
    for k in modified:
        print(f"  modified: {k}")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic metrics, spec, link, and sync checker for Agent Skills."
    )
    parser.add_argument("target", nargs="?", help="Skill directory or SKILL.md path")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report")
    parser.add_argument(
        "--diff-check",
        nargs=2,
        metavar=("DIR_A", "DIR_B"),
        help="Check symlink/drift between repo and installed skill directories",
    )
    args = parser.parse_args()

    if args.diff_check:
        return diff_check(args.diff_check[0], args.diff_check[1])

    if not args.target:
        parser.print_usage(sys.stderr)
        return 2

    report = audit_target(args.target)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human_report(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
