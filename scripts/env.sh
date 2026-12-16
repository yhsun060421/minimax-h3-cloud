#!/usr/bin/env bash
# 将本项目的全部配置/数据/状态重定向到项目目录内（Git Bash / POSIX）
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && (pwd -W 2>/dev/null || pwd) | tr -d '\r')"
export COMPSHARE_CONFIG_FILE="$PROJECT_ROOT/config/compshare/config.json"
export XDG_CONFIG_HOME="$PROJECT_ROOT/config"
export XDG_DATA_HOME="$PROJECT_ROOT/data"
export XDG_STATE_HOME="$PROJECT_ROOT/state"
export COMPSHARE_CLI_PATH="$PROJECT_ROOT/.venv/Scripts/compshare.exe"
export MINIMAX_H3_SSH_ASKPASS_PATH="$PROJECT_ROOT/.venv/Scripts/compshare-ssh-askpass.exe"
export MINIMAX_H3_COMFY_USER_DIR="$PROJECT_ROOT/config/comfyui-user"
export MINIMAX_H3_COMFY_MODELS_DIR="$PROJECT_ROOT/data/comfyui-models"
export MINIMAX_H3_PROMPT_REWRITER_DIR="$PROJECT_ROOT/vendor/MiniMax-H3-Prompt-Rewriter"
export PATH="$PROJECT_ROOT/.venv/Scripts:$PATH"
