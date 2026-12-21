#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""视频 Agent 环境自检：只检查文件/程序是否存在，不读取或打印任何密钥值。"""
from __future__ import annotations
import json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OK, WARN, FAIL = "OK", "WARN", "FAIL"

def check_cmd(name):
    p = shutil.which(name)
    if not p:
        return FAIL, f"{name} 不在 PATH"
    try:
        r = subprocess.run([p, "--version"], capture_output=True, text=True, timeout=10)
        v = (r.stdout or r.stderr).splitlines()[0][:80] if (r.stdout or r.stderr) else ""
        return OK, f"{p} {v}"
    except Exception as e:
        return WARN, f"{p} ({e})"

def check_file(rel, required=False, hint=""):
    p = ROOT / rel
    if p.exists() and p.stat().st_size > 0:
        return OK, f"{rel} 存在（{p.stat().st_size} bytes）"
    return (FAIL if required else WARN), f"{rel} 缺失" + (f"：{hint}" if hint else "")

def main():
    rows = []
    rows.append(check_cmd("node"))
    for exe in ("ffmpeg.exe", "ffprobe.exe"):
        p = ROOT / "tools/ffmpeg/bin" / exe
        if p.exists():
            rows.append((OK, f"tools/ffmpeg/bin/{exe} 存在"))
        else:
            rows.append(check_cmd(exe[:-4]))
    rows.append(check_file("vendor/MiniMax-H3-Cloud/plugins/minimax-h3-cloud/runtime/scripts/h3-cloud.mjs", True))
    rows.append(check_file("vendor/MiniMax-H3-Prompt-Rewriter/README.md", False, "上游提示词重写器"))
    rows.append(check_file(".claude/skills/sound/scripts/sfx.py", True, "sound skill（音效检索/下载）"))
    rows.append(check_file("scripts/sound_skill.py", True, "sound skill 封装入口"))
    rows.append(check_file("config/compshare/config.example.json", True))
    rows.append(check_file("config/hualong/config.example.json", True))
    rows.append(check_file("config/volcengine/config.example.json", True))
    for f, label in [("config/compshare/config.json", "优云智算凭证"), ("config/hualong/config.json", "火龙 API Key"),
                     ("config/volcengine/config.json", "豆包/火山语音 Key"), ("config/minimax-h3-cloud/config.json", "H3 实例配置")]:
        rows.append(check_file(f, False, f"{label}（按 config/README.md 从 example 复制并填写，gitignored）"))
    print("视频 Agent 环境自检（不打印任何密钥值）")
    bad = 0
    for st, msg in rows:
        print(f"[{st}] {msg}")
        if st == FAIL: bad += 1
    print("结果：", "通过" if bad == 0 else f"{bad} 项失败（请按 README / config/README.md 配置）")
    return 0 if bad == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
