#!/usr/bin/env bash
# MiniMax H3 提示词重写器命令行入口（Git Bash / POSIX）
# 用法：./scripts/h3-prompt.sh <profiles|guides|build|rewrite|check> [参数...]
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/env.sh"
exec "$PROJECT_ROOT/.venv/Scripts/python.exe" "$PROJECT_ROOT/scripts/h3_prompt.py" "$@"
