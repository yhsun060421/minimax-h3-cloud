# 将本项目的全部配置/数据/状态重定向到项目目录内（PowerShell）
$script:ProjectRoot = Split-Path -Parent $PSScriptRoot

$env:COMPSHARE_CONFIG_FILE = Join-Path $ProjectRoot "config\compshare\config.json"
$env:XDG_CONFIG_HOME = Join-Path $ProjectRoot "config"
$env:XDG_DATA_HOME = Join-Path $ProjectRoot "data"
$env:XDG_STATE_HOME = Join-Path $ProjectRoot "state"
$env:COMPSHARE_CLI_PATH = Join-Path $ProjectRoot ".venv\Scripts\compshare.exe"
$env:MINIMAX_H3_SSH_ASKPASS_PATH = Join-Path $ProjectRoot ".venv\Scripts\compshare-ssh-askpass.exe"
$env:MINIMAX_H3_COMFY_USER_DIR = Join-Path $ProjectRoot "config\comfyui-user"
$env:MINIMAX_H3_COMFY_MODELS_DIR = Join-Path $ProjectRoot "data\comfyui-models"
$env:MINIMAX_H3_PROMPT_REWRITER_DIR = Join-Path $ProjectRoot "vendor\MiniMax-H3-Prompt-Rewriter"
$env:PATH = (Join-Path $ProjectRoot ".venv\Scripts") + ";" + $env:PATH
