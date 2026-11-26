#!/usr/bin/env bash
# Sync this repo to the global install ~/.agents/skills/optimize-skills (one-way: repo → install).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${HOME}/.agents/skills/optimize-skills"

EXCLUDES=(
  ".git"
  ".gitignore"
  ".DS_Store"
  "sync-installed.sh"
  "README.md"
)

RSYNC_EXCLUDES=()
DIFF_EXCLUDES=()
for pattern in "${EXCLUDES[@]}"; do
  RSYNC_EXCLUDES+=(--exclude="${pattern}")
  DIFF_EXCLUDES+=(-x "${pattern}")
done

mkdir -p "${DEST}"
rsync -a --delete "${RSYNC_EXCLUDES[@]}" "${REPO}/" "${DEST}/"

diff -r "${DIFF_EXCLUDES[@]}" "${REPO}" "${DEST}" >/dev/null
echo "synced: ${REPO} → ${DEST} (verified identical)"
