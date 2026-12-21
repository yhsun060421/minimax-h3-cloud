#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用架构的 sound skill 入口：调用 `.claude/skills/sound/scripts/sfx.py`，
默认只搜索 CC0 素材，并把 Freesound 搜索缓存放在项目内 `data/sound-skill/cache`。

用法（等价于 sound skill 的 sfx.py）：
  python scripts/sound_skill.py freesound "soft whoosh" --license cc0 --urls
  python scripts/sound_skill.py get <out_dir> fs:<id> [fs:<id> ...]
"""
from __future__ import annotations
import os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude" / "skills" / "sound" / "scripts" / "sfx.py"
CACHE = ROOT / "data" / "sound-skill" / "cache"


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not SKILL.is_file():
        sys.stderr.write(f"未找到 sound skill: {SKILL}\n")
        return 2
    # 架构约定：制作音效时先用 sound skill 搜索真实素材，默认仅选 CC0
    if args and args[0] == "freesound" and "--license" not in args:
        args += ["--license", "cc0"]
    env = dict(os.environ)
    env["SFX_CACHE_DIR"] = str(CACHE)
    return subprocess.call([sys.executable, str(SKILL), *args], env=env)


if __name__ == "__main__":
    raise SystemExit(main())
