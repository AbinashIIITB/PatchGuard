#!/usr/bin/env bash
set -euo pipefail

IMAGE_NAME="${PATCHGUARD_SANDBOX_IMAGE:-patchguard-sandbox:latest}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "Building sandbox image: ${IMAGE_NAME}"
docker build -t "${IMAGE_NAME}" -f "${ROOT_DIR}/docker/Dockerfile.sandbox" "${ROOT_DIR}"
