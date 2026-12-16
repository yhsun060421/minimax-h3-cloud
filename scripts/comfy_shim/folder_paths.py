"""最小化的 ComfyUI folder_paths 兼容层。

让 vendor/MiniMax-H3-Prompt-Rewriter 的纯 Python 模块（尤其是 guides.py）
在没有完整 ComfyUI 的环境里也能把配置和指南写到本项目目录内。
"""

from __future__ import annotations

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_USER_DIR = _PROJECT_ROOT / "config" / "comfyui-user"
models_dir = str(Path(os.environ.get("MINIMAX_H3_COMFY_MODELS_DIR") or (_PROJECT_ROOT / "data" / "comfyui-models")))


def get_user_directory() -> str:
    return str(Path(os.environ.get("MINIMAX_H3_COMFY_USER_DIR") or _DEFAULT_USER_DIR))


def get_output_directory() -> str:
    return str(_PROJECT_ROOT / "data" / "prompt-rewriter")


def get_folder_paths(name: str):
    return []


def add_model_folder_path(name: str, path: str, is_default: bool = False) -> None:
    return None


def get_filename_list(name: str):
    return []
