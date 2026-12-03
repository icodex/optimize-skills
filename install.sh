#!/usr/bin/env bash
# Install the runtime bundle using only Bash and standard Unix file utilities.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
MODE=install
if [[ "${1:-}" == --help || "${1:-}" == -h ]]; then
  printf 'Usage: bash install.sh [--check] [DESTINATION]\n'
  exit 0
fi
if [[ "${1:-}" == --check ]]; then MODE=check; shift; fi
if [[ $# -gt 1 || "${1:-}" == -* ]]; then
  printf 'Usage: bash install.sh [--check] [DESTINATION]\n' >&2
  exit 2
fi
DEST="${1:-${HOME:?HOME must be set}/.agents/skills/optimize-skills}"

fail() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

# Resolve parent symlinks before checking overlap, without creating directories.
resolve_parent() {
  local rest="$1" part result=/
  while [[ -n "$rest" ]]; do
    part="${rest%%/*}"
    if [[ "$rest" == */* ]]; then rest="${rest#*/}"; else rest=; fi
    case "$part" in
      ''|.) continue ;;
      ..) result="${result%/*}"; result="${result:-/}"; continue ;;
    esac
    result="${result%/}/$part"
    if [[ -d "$result" ]]; then
      result="$(cd "$result" && pwd -P)"
    elif [[ -e "$result" || -L "$result" ]]; then
      fail "parent is not a directory: $result"
    fi
  done
  printf '%s\n' "$result"
}

[[ "$DEST" == /* ]] || DEST="$PWD/$DEST"
while [[ "$DEST" != / && "$DEST" == */ ]]; do DEST="${DEST%/}"; done
NAME="${DEST##*/}"
case "$NAME" in ''|.|..) fail 'destination must name a skill directory' ;; esac
PARENT="$(resolve_parent "${DEST%/*}")"
DEST="${PARENT%/}/$NAME"
case "$DEST/" in "$REPO/"|"$REPO/"*) fail 'destination is inside the source bundle' ;; esac
case "$REPO/" in "$DEST/"*) fail 'destination contains the source bundle' ;; esac
[[ ! -L "$DEST" ]] || fail "destination is a symlink: $DEST"
[[ ! -e "$DEST" || -d "$DEST" ]] || fail "destination is not a directory: $DEST"

# Recognize previous installs, but refuse to replace arbitrary existing directories.
if [[ -d "$DEST" ]]; then
  [[ -f "$DEST/SKILL.md" && ! -L "$DEST/SKILL.md" &&
     -d "$DEST/references" && -d "$DEST/scripts" ]] &&
    grep -qx 'name: optimize-skills' "$DEST/SKILL.md" ||
    fail "destination is not an optimize-skills installation: $DEST"
elif [[ "$MODE" == check ]]; then
  fail "installation is missing: $DEST"
fi

WORK=
cleanup() {
  local status=$?
  trap - EXIT HUP INT TERM
  if [[ -n "$WORK" ]]; then
    if [[ -d "$WORK/old" ]]; then
      if [[ ! -e "$DEST" && ! -L "$DEST" ]] && mv "$WORK/old" "$DEST"; then
        printf 'restored: %s\n' "$DEST" >&2
      else
        printf 'error: previous installation retained at %s/old\n' "$WORK" >&2
        exit 1
      fi
    fi
    rm -rf "$WORK"
  fi
  exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

mkdir -p "$PARENT"
WORK="$(mktemp -d "$PARENT/.optimize-skills.XXXXXX")"
STAGE="$WORK/new"
mkdir "$STAGE"
shopt -s nullglob dotglob
PAYLOAD=("$REPO/SKILL.md" "$REPO/references" "$REPO/scripts")
for entry in "$REPO/assets" "$REPO/LICENSE" "$REPO"/LICENSE.* "$REPO/NOTICE" "$REPO"/NOTICE.*; do
  [[ ! -e "$entry" && ! -L "$entry" ]] || PAYLOAD+=("$entry")
done
for entry in "${PAYLOAD[@]}"; do
  [[ -e "$entry" || -L "$entry" ]] || fail "missing runtime entry: $entry"
  cp -R -P -p "$entry" "$STAGE/"
done
find "$STAGE" \( -name .DS_Store -o -name __pycache__ -o -name '*.pyc' \) -prune -exec rm -rf {} +

is_generated() {
  case "${1##*/}" in .DS_Store|__pycache__|*.pyc) return 0 ;; *) return 1 ;; esac
}

# Compare content, types, links and executable status; never follow source links.
# Filter modes: no = exact, source = require a clean copy, both = runtime drift check.
same_tree() {
  local left="$1" right="$2" filtered="${3:-no}" entry other
  if [[ -L "$left" ]]; then
    [[ -L "$right" && "$(readlink "$left")" == "$(readlink "$right")" ]]
  elif [[ -L "$right" ]]; then
    return 1
  elif [[ -d "$left" ]]; then
    [[ -d "$right" ]] || return 1
    for entry in "$left"/*; do
      if [[ "$filtered" != no ]] && is_generated "$entry"; then continue; fi
      same_tree "$entry" "$right/${entry##*/}" "$filtered" || return 1
    done
    for other in "$right"/*; do
      entry="$left/${other##*/}"
      if is_generated "$other"; then
        case "$filtered" in source) return 1 ;; both) continue ;; esac
      fi
      [[ -e "$entry" || -L "$entry" ]] || return 1
    done
  else
    [[ -f "$left" && -f "$right" ]] || return 1
    cmp -s "$left" "$right" || return 1
    [[ ( -x "$left" && -x "$right" ) || ( ! -x "$left" && ! -x "$right" ) ]]
  fi
}

verify_payload() {
  local entry
  for entry in "${PAYLOAD[@]}"; do
    same_tree "$entry" "$1/${entry##*/}" source || fail "runtime entry differs: ${entry##*/}"
  done
}
verify_payload "$STAGE"
if [[ "$MODE" == check ]]; then
  same_tree "$STAGE" "$DEST" both || fail "installation differs: $DEST"
  printf 'identical: %s (runtime content, links and executable status)\n' "$DEST"
  exit 0
fi

# Single writer only. These two renames have a brief gap, not an atomic upgrade.
if [[ -d "$DEST" ]]; then mv "$DEST" "$WORK/old"; fi
mv "$STAGE" "$DEST"
verify_payload "$DEST"
if [[ -d "$WORK/old" ]]; then rm -rf "$WORK/old"; fi
printf 'installed: %s → %s\n' "$REPO" "$DEST"
