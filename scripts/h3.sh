#!/usr/bin/env bash
# MiniMax H3 插件入口封装（Git Bash / POSIX）
# 用法：./scripts/h3.sh <onboard|provision|cloud> [参数...]
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/env.sh"

RUNTIME_DIR="$PROJECT_ROOT/vendor/MiniMax-H3-Cloud/plugins/minimax-h3-cloud/runtime"
if [ $# -lt 1 ]; then
  echo "用法: h3.sh <onboard|provision|cloud> [参数...]"
  exit 1
fi
CMD="$1"; shift
case "$CMD" in
  onboard)   exec node "$RUNTIME_DIR/scripts/h3-onboard.mjs" "$@" ;;
  provision) exec node "$RUNTIME_DIR/scripts/h3-provision.mjs" "$@" ;;
  cloud)     exec node "$RUNTIME_DIR/scripts/h3-cloud.mjs" "$@" ;;
  comfy)     exec node "$RUNTIME_DIR/scripts/h3-comfy.mjs" "$@" ;;
  diagnose)  exec node "$RUNTIME_DIR/scripts/h3-transport-diagnose.mjs" "$@" ;;
  *) echo "未知子命令: $CMD（可用：onboard / provision / cloud / comfy / diagnose）"; exit 1 ;;
esac
