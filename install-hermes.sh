#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${HERMES_SEO_REPO:-https://github.com/Slait/hermes-seo.git}"
REF="${HERMES_SEO_REF:-feature/hermes-seo-russia}"
HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
INSTALL_DIR="${HERMES_HOME}/seo-russia"
SKILLS_DIR="${HERMES_HOME}/skills/seo-russia"
MARKER=".hermes-seo-russia-managed"

command -v git >/dev/null 2>&1 || { echo "Git is required." >&2; exit 2; }
command -v hermes >/dev/null 2>&1 || { echo "Hermes Agent CLI is required (hermes not found on PATH)." >&2; exit 2; }

mkdir -p "${HERMES_HOME}"
if [[ -d "${INSTALL_DIR}/.git" ]]; then
  if [[ -n "$(git -C "${INSTALL_DIR}" status --porcelain)" ]]; then
    echo "Refusing to update ${INSTALL_DIR}: local changes are present. Commit or back them up first." >&2
    exit 2
  fi
  git -C "${INSTALL_DIR}" fetch origin "+refs/heads/${REF}:refs/remotes/origin/${REF}"
  git -C "${INSTALL_DIR}" checkout -B "${REF}" "origin/${REF}"
else
  if [[ -e "${INSTALL_DIR}" ]]; then
    echo "Refusing to overwrite non-Git path: ${INSTALL_DIR}" >&2
    exit 2
  fi
  git clone --depth 1 --branch "${REF}" "${REPO_URL}" "${INSTALL_DIR}"
fi

if [[ -e "${SKILLS_DIR}" && ! -f "${SKILLS_DIR}/${MARKER}" ]]; then
  echo "Refusing to overwrite existing unmanaged skills directory: ${SKILLS_DIR}" >&2
  exit 2
fi

echo "Preparing the isolated Python runtime (Chromium is optional)..."
if ! "${INSTALL_DIR}/scripts/hermes-seo" setup --skip-browser; then
  echo "Runtime setup failed. The previous installed Skills were left untouched." >&2
  exit 2
fi
if [[ -d "${SKILLS_DIR}" ]]; then
  backup_root="${HERMES_HOME}/cache"
  mkdir -p "${backup_root}"
  backup="${backup_root}/seo-russia-skills-backup-$(date +%Y%m%d-%H%M%S)"
  mv "${SKILLS_DIR}" "${backup}"
  echo "Previous managed skills backed up to: ${backup}"
fi
mkdir -p "${SKILLS_DIR}"
cp -a "${INSTALL_DIR}/hermes/skills/." "${SKILLS_DIR}/"
touch "${SKILLS_DIR}/${MARKER}"

echo "Hermes SEO Russia installed."
echo "Repository: ${INSTALL_DIR}"
echo "Skills:     ${SKILLS_DIR}"
echo "Run:        hermes skills list"
echo "Runtime:    ${INSTALL_DIR}/scripts/hermes-seo doctor --json"
echo "Optional browser rendering: ${INSTALL_DIR}/scripts/hermes-seo setup"
echo "To update, rerun this installer. It backs up the previous managed skills directory."
