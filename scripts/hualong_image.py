#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
火龙 AI（GPT-Image-2.6）生图 CLI。
- 凭证只从 config/hualong/config.json 读取，不打印、不写入日志。
- 无参考图时走 /v1/images/generations；带人物建模参考图时走 /v1/images/edits（多图 multipart）。
- 4K 尺寸用显式像素 4096x2304（16:9）或 2304x4096（9:16）；"4K" 字符串上游会 502。
"""
import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "hualong" / "config.json"


def load_cfg():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if not cfg.get("apiKey") or not cfg.get("baseUrl"):
        raise RuntimeError("config/hualong/config.json 缺少 baseUrl/apiKey")
    return cfg


def generate_image(prompt, output, model=None, size="4096x2304", refs=None, timeout=300, cfg=None):
    cfg = cfg or load_cfg()
    model = model or cfg.get("imageModel") or "gpt-image-2.6-flare-official"
    base = cfg["baseUrl"].rstrip("/")
    headers = {"Authorization": "Bearer " + cfg["apiKey"]}
    refs = [Path(r) for r in (refs or []) if r]
    t0 = time.time()
    if refs:
        files = []
        handles = []
        try:
            for r in refs:
                fh = open(r, "rb")
                handles.append(fh)
                files.append(("image", (r.name, fh, "image/png" if r.suffix.lower() == ".png" else "image/jpeg")))
            data = {
                "model": model,
                "prompt": prompt,
                "n": "1",
                "size": size,
            }
            resp = requests.post(f"{base}/v1/images/edits", headers=headers, files=files, data=data, timeout=timeout)
        finally:
            for fh in handles:
                fh.close()
    else:
        resp = requests.post(
            f"{base}/v1/images/generations",
            headers=headers,
            json={"model": model, "prompt": prompt, "n": 1, "size": size},
            timeout=timeout,
        )
    elapsed = round(time.time() - t0, 1)
    if resp.status_code != 200:
        raise RuntimeError(f"生图失败 HTTP {resp.status_code}: {resp.text[:400]}")
    payload = resp.json()
    item = (payload.get("data") or [{}])[0]
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if item.get("b64_json"):
        output.write_bytes(base64.b64decode(item["b64_json"]))
    elif item.get("url"):
        r = requests.get(item["url"], timeout=timeout)
        r.raise_for_status()
        output.write_bytes(r.content)
    else:
        raise RuntimeError(f"生图响应没有 b64_json/url: {list(item.keys())}")
    return {"output": str(output), "bytes": output.stat().st_size, "elapsed": elapsed, "model": model, "size": size, "refs": len(refs)}


def main():
    ap = argparse.ArgumentParser(description="火龙 GPT-Image-2.6 生图")
    ap.add_argument("--prompt", help="提示词文本")
    ap.add_argument("--prompt-file", help="提示词文件（UTF-8）")
    ap.add_argument("--output", required=True, help="输出图片路径")
    ap.add_argument("--model", default=None, help="模型 ID，默认读 config")
    ap.add_argument("--size", default="4096x2304", help="显式像素尺寸，默认 4096x2304（16:9 4K）")
    ap.add_argument("--ref", action="append", default=[], help="人物/场景参考图，可重复")
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args()
    prompt = args.prompt
    if args.prompt_file:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    if not prompt:
        ap.error("需要 --prompt 或 --prompt-file")
    result = generate_image(prompt=prompt, output=args.output, model=args.model, size=args.size, refs=args.ref, timeout=args.timeout)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
