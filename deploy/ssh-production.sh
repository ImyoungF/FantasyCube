#!/usr/bin/env bash
# Project-local production SSH entry point. It deliberately avoids ssh-agent
# and the user's global SSH configuration, so it works from a fresh session.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SSH_CONFIG="$PROJECT_DIR/.secrets/ssh_config"

if [[ ! -r "$SSH_CONFIG" ]]; then
  echo "Missing private SSH configuration: $SSH_CONFIG" >&2
  exit 1
fi

exec ssh -F "$SSH_CONFIG" fantasycube-prod "$@"
