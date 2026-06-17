#!/usr/bin/env bash
set -euo pipefail

# Applies local MRPT patches to the MRPT git checkout used by mrpt_ros ExternalProject builds.
#
# Usage:
#   scripts/apply_mrpt_patches.sh <mrpt_source_dir>
#
# Notes:
# - Idempotent: if already applied, it does nothing.

MRPT_SOURCE_DIR="${1:-}"
if [[ -z "${MRPT_SOURCE_DIR}" ]]; then
  echo "Usage: $0 <mrpt_source_dir>" >&2
  exit 2
fi

PATCH_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/patches"
PATCH_GLOB="${PATCH_DIR}/mrpt-*.patch"

shopt -s nullglob
PATCH_FILES=(${PATCH_GLOB})
shopt -u nullglob

if [[ ${#PATCH_FILES[@]} -eq 0 ]]; then
  echo "No MRPT patch files found at: ${PATCH_GLOB}" >&2
  exit 3
fi

cd "${MRPT_SOURCE_DIR}"

git reset --hard HEAD >/dev/null
git clean -fd >/dev/null

for patch_file in "${PATCH_FILES[@]}"; do
  if git apply --reverse --check "${patch_file}" >/dev/null 2>&1; then
    echo "MRPT patch already applied: $(basename "${patch_file}")"
  else
    echo "Applying MRPT patch: $(basename "${patch_file}")"
    git apply "${patch_file}"
  fi
done
