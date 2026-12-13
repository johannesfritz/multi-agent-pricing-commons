#!/usr/bin/env bash
# Fetch Anthropic's untouched upstream simulation harness at the exact pinned commit
# used in Hall et al. (9 December 2026). Zero upstream bytes are modified.
set -euo pipefail

UPSTREAM_URL="https://github.com/anthropics/multi-agent-political-economy.git"
UPSTREAM_COMMIT="29170f74b16c08026b782281bc0ea0f052837132"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${ROOT_DIR}/upstream/multi-agent-political-economy"

mkdir -p "${ROOT_DIR}/upstream"

if [[ -d "${TARGET_DIR}/.git" ]]; then
  CURRENT="$(git -C "${TARGET_DIR}" rev-parse HEAD)"
  DIRTY="$(git -C "${TARGET_DIR}" status --porcelain)"
  if [[ -n "${DIRTY}" ]]; then
    echo "ERROR: Upstream checkout ${TARGET_DIR} has uncommitted modifications:" >&2
    echo "${DIRTY}" >&2
    exit 1
  fi
  if [[ "${CURRENT}" == "${UPSTREAM_COMMIT}" ]]; then
    echo "Upstream already pinned and clean at ${UPSTREAM_COMMIT}: ${TARGET_DIR}"
    exit 0
  fi
  git -C "${TARGET_DIR}" fetch --depth 1 origin "${UPSTREAM_COMMIT}"
  git -C "${TARGET_DIR}" checkout --detach "${UPSTREAM_COMMIT}"
else
  git clone --no-checkout --filter=blob:none "${UPSTREAM_URL}" "${TARGET_DIR}"
  git -C "${TARGET_DIR}" fetch --depth 1 origin "${UPSTREAM_COMMIT}"
  git -C "${TARGET_DIR}" checkout --detach "${UPSTREAM_COMMIT}"
fi

if [[ -n "$(git -C "${TARGET_DIR}" status --porcelain)" ]]; then
  echo "ERROR: Upstream working tree is not clean after checkout." >&2
  exit 1
fi
echo "Verified clean upstream commit: $(git -C "${TARGET_DIR}" rev-parse HEAD)"
