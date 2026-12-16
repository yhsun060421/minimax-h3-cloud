#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把本地图片/视频上传到大智画布媒体库（/api/canvas/media），返回 canvas 可用 URL。"""
import argparse
import json
import sys
import urllib.parse
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CONN = ROOT / "data/dazhi/data/connection.json"
SCOPE_ID = "a86574f2-c829-4a15-8c67-56f5bfd0ec03"
PROJECT_ID = "058ec7ff-61d3-417f-abab-1a808f978c23"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--mime", default="")
    args = ap.parse_args()
    token = json.loads(CONN.read_text(encoding="utf-8"))["token"]
    base = "http://127.0.0.1:8191"
    h = {"Authorization": "Bearer " + token}
    scope = requests.get(f"{base}/api/creation/scopes/{SCOPE_ID}", headers=h, timeout=20).json()["result"]
    q = urllib.parse.urlencode({
        "scopeId": SCOPE_ID,
        "scopeRevision": scope["revision"],
        "scopeLease": scope["lease"],
        "projectId": PROJECT_ID,
    })
    p = Path(args.file)
    mime = args.mime
    if not mime:
        ext = p.suffix.lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".mp4": "video/mp4", ".webm": "video/webm"}.get(ext, "application/octet-stream")
    r = requests.post(f"{base}/api/canvas/media?{q}", headers={**h, "Content-Type": mime}, data=p.read_bytes(), timeout=180)
    print(r.status_code, r.text[:1000])
    if r.status_code not in (200, 201):
        sys.exit(1)


if __name__ == "__main__":
    main()
