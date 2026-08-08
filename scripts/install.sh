#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
TARGET_WORKSPACE="${1:-${OFFERPILOT_OPENCLAW_WORKSPACE:-$REPO_ROOT}}"

OFFERPILOT_PYTHON_BIN="${OFFERPILOT_PYTHON_BIN:-}"
if [[ -z "$OFFERPILOT_PYTHON_BIN" ]]; then
  for candidate in python3.13 python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))'; then
      OFFERPILOT_PYTHON_BIN="$(command -v "$candidate")"
      break
    fi
  done
fi
if [[ -z "$OFFERPILOT_PYTHON_BIN" ]]; then
  echo "Python 3.11 or newer is required." >&2
  exit 1
fi

"$OFFERPILOT_PYTHON_BIN" -m venv "$REPO_ROOT/.venv"
"$REPO_ROOT/.venv/bin/python" -m pip install --upgrade pip
"$REPO_ROOT/.venv/bin/python" -m pip install pyyaml jsonschema jinja2 pytest hypothesis
"$REPO_ROOT/.venv/bin/python" -m pip install --no-deps -e "$REPO_ROOT"
"$REPO_ROOT/.venv/bin/python" -m offerpilot init

if [[ "$TARGET_WORKSPACE" == "$REPO_ROOT" ]]; then
  echo "Skills are already at the active workspace root: $REPO_ROOT/skills"
else
  mkdir -p "$TARGET_WORKSPACE/skills"
  for skill_dir in "$REPO_ROOT"/skills/*; do
    skill_name="$(basename "$skill_dir")"
    if command -v openclaw >/dev/null 2>&1; then
      (cd "$TARGET_WORKSPACE" && openclaw skills install "$skill_dir" --as "$skill_name" --force)
    else
      ln -sfn "$skill_dir" "$TARGET_WORKSPACE/skills/$skill_name"
    fi
  done
fi

echo "OfferPilot installed."
echo "Next: export OFFERPILOT_CHAT_ID=123456789; bash scripts/register_cron.sh"
