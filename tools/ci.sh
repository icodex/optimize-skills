#!/usr/bin/env bash
# Run every check CI runs, locally and in the same order.
#
#   tools/ci.sh           offline checks only (no network)
#   tools/ci.sh --online  also validate the skill format with skills-ref
#   tools/ci.sh --list    print the discovered test files and exit
#
# Every tests/test_*.py file is discovered automatically, so adding a test file
# needs no edit here or in the workflow.
#
# Exit codes: 0 all selected checks passed, 1 a check failed, 2 setup problem.
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
ONLINE=0
LIST=0
for arg in "$@"; do
  case "$arg" in
    --online) ONLINE=1 ;;
    --list) LIST=1 ;;
    -h|--help) sed -n '2,11p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) printf 'error: unknown argument: %s\n' "$arg" >&2; exit 2 ;;
  esac
done

cd "$REPO" || exit 2
export PYTHONDONTWRITEBYTECODE=1

# The format validator compares the directory name with the frontmatter name.
# A differently named clone (e.g. "repo") is a setup error, not a skill defect.
expected_dir="$(sed -n 's/^name: *//p' SKILL.md | head -1 | tr -d '"'"'"' ')"
if [[ -n "$expected_dir" && "${REPO##*/}" != "$expected_dir" ]]; then
  printf 'error: checkout directory is %s but SKILL.md declares name %s\n' \
    "${REPO##*/}" "$expected_dir" >&2
  printf 'hint: rename the directory or clone into %s; the format check requires the match\n' \
    "$expected_dir" >&2
  exit 2
fi

shopt -s nullglob
test_files=(tests/test_*.py)

if (( ${#test_files[@]} == 0 )); then
  printf 'error: no tests/test_*.py found; refusing to report a pass with nothing to run\n' >&2
  exit 2
fi

if (( LIST )); then
  printf '%s\n' "${test_files[@]##*/}"
  exit 0
fi

failed=0
run() {
  local label="$1"; shift
  printf '\n=== %s ===\n' "$label"
  if "$@"; then
    printf 'PASS: %s\n' "$label"
  else
    local rc=$?
    printf 'FAIL: %s (exit %s)\n' "$label" "$rc"
    failed=1
  fi
}

# One suite per file keeps a failure attributed to its own file.
for file in "${test_files[@]}"; do
  name="${file##*/}"
  run "$name" python3 -m unittest discover -s tests -p "$name"
done

if (( ONLINE )); then
  run "skill format (skills-ref)" python3 tools/check_spec.py .
else
  printf '\n=== skill format (skills-ref) ===\nSKIP: offline run; pass --online to validate the format\n'
fi

printf '\n'
if (( failed )); then
  printf 'CI: FAILED\n'
  exit 1
fi
printf 'CI: PASSED%s\n' "$( (( ONLINE )) && printf ' (online)' || printf ' (offline)')"
