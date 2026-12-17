#!/usr/bin/env python3
"""Publish newly accepted White Gloves V2 media to a Dazhi canvas via its normal media API.

The publisher never touches browser storage. It uploads media, then writes an importable
manifest for the canvas UI. Inputs are content-hash tracked for safe --resume reruns.
"""
from __future__ import annotations
import argparse, hashlib, json, mimetypes, os, sys, urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import requests

ROOT = Path(__file__).resolve().parents[1]
FILM = ROOT / "data/film-projects/white-gloves-v2"
CONNECTION = ROOT / "data/dazhi/data/connection.json"
DEFAULT_STATE = FILM / "output/canvas-v2-state.json"
EXPORT = FILM / "output/canvas-v2-export.json"
BASE = os.environ.get("DAZHI_BASE_URL", "http://127.0.0.1:8191").rstrip("/")
STAGE_CHOICES = ("keyframes", "audio", "clips", "final", "final-ink-v3", "final-ink-v3-hero", "all")


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists(): return default
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""): h.update(part)
    return h.hexdigest()


def candidates(stage: str) -> list[tuple[str, Path, str]]:
    out: list[tuple[str, Path, str]] = []
    if stage in ("keyframes", "all"):
        # Deliberately enumerate only the accepted root; rejected-layout-v01 is excluded.
        for p in sorted((FILM / "keyframes").glob("s??_*.png")):
            out.append((p.stem, p, "keyframe"))
    if stage in ("audio", "all"):
        for p in sorted((FILM / "audio/previews").glob("*.wav")):
            out.append(("audio-preview-" + p.stem, p, "audio-preview"))
    if stage in ("clips", "all"):
        for group, label in (("clips", "storyclip"), ("bridges", "H3bridge")):
            for p in sorted((FILM / group).glob("*/video.mp4")):
                key = p.parent.name
                out.append((f"{label}-{key}", p, label))
        for p in sorted((FILM / "clips").glob("*/video.mp4")):
            # Included above as storyclip; avoid duplicate if glob behavior changes.
            pass
    if stage in ("final", "all"):
        p = FILM / "output/white-gloves-4k-v2-canvas.mp4"
        if p.is_file(): out.append(("final-4k", p, "final"))
    if stage == "final-ink-v3":
        p = FILM / "output/white-gloves-4k-v2-ink-v3-canvas.mp4"
        if p.is_file(): out.append(("final-ink-v3-4k", p, "final-ink-v3"))
        sheet = FILM / "output/ink-v3-cue-contact-sheet.jpg"
        if sheet.is_file(): out.append(("ink-v3-cue-contact-sheet", sheet, "design-review"))
    if stage == "final-ink-v3-hero":
        p = FILM / "output/white-gloves-4k-v2-ink-v3-hero-canvas.mp4"
        if p.is_file(): out.append(("final-ink-v3-hero-4k", p, "final-ink-v3-hero"))
        sheet = FILM / "output/ink-v3-hero-cue-contact-sheet.jpg"
        if sheet.is_file(): out.append(("ink-v3-hero-contact-sheet", sheet, "design-review"))
    # unique by resolved path
    seen=set(); unique=[]
    for row in out:
        key=str(row[1].resolve()).casefold()
        if key not in seen: seen.add(key); unique.append(row)
    return unique


def make_nodes(manifest: dict, scope: dict) -> list[dict]:
    """Portable import descriptions, not direct writes to localForage/IndexedDB."""
    nodes=[]
    for item in manifest.get("assets", []):
        nodes.append({"id": item["node_id"], "kind": "media", "title": item["title"],
                      "media_type": "image" if item.get("mime", "").startswith("image/") else "video" if item.get("mime", "").startswith("video/") else "audio", "url": item["url"],
                      "source_sha256": item["sha256"], "stage": item["stage"]})
    note=manifest.get("production_note")
    if note:
        nodes.append({"id":"white-gloves-v2-production-note", "kind":"text", "title":"白手套 V2 制作记录", "text":note})
    return nodes


def main() -> int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", default="white-gloves-v2")
    ap.add_argument("--stage", choices=STAGE_CHOICES, default="all")
    ap.add_argument("--resume", action="store_true", help="reuse matching successful uploads by SHA-256")
    ap.add_argument("--scope-id", default="")
    ap.add_argument("--project-id", default="")
    ap.add_argument("--canvas-project-id", default="")
    ap.add_argument("--state", type=Path, default=DEFAULT_STATE)
    ap.add_argument("--create-scope", action="store_true", help="create a separate free-creation scope via the normal API")
    ap.add_argument("--dry-run", action="store_true")
    args=ap.parse_args()
    if args.project != "white-gloves-v2": ap.error("only --project white-gloves-v2 is supported")
    if not CONNECTION.is_file(): ap.error(f"missing local auth file: {CONNECTION}")
    creds=read_json(CONNECTION,{})
    token=creds.get("token")
    if not token: ap.error("connection.json has no local API token")
    state=read_json(args.state,{"version":1,"assets":[],"input_hashes":{}})
    state.setdefault("assets",[]); state.setdefault("input_hashes",{})
    owner={"scope_id":args.scope_id or state.get("scope_id", ""),
           "project_id":args.project_id or state.get("project_id", ""),
           "canvas_project_id":args.canvas_project_id or state.get("canvas_project_id", "")}
    selected=candidates(args.stage)
    if not selected and args.stage in ("keyframes","clips","final","final-ink-v3", "final-ink-v3-hero"):
        print(f"No eligible {args.stage} media currently exists; nothing uploaded.")
    if args.dry_run:
        print(json.dumps({"stage":args.stage,"eligible":[{"name":n,"path":str(p),"sha256":sha(p)} for n,p,_ in selected],"owner":owner},ensure_ascii=False,indent=2))
        return 0
    session=requests.Session(); session.headers.update({"Authorization":"Bearer "+token})
    if args.create_scope:
        if owner["scope_id"]: raise RuntimeError("scope already configured; refusing to create another")
        edition="ink-v3-hero" if args.stage == "final-ink-v3-hero" else "ink-v3" if args.stage in ("final-ink-v3", "final-ink-v3-hero") else "v2"
        intent="white-gloves-"+edition+"-canvas-"+hashlib.sha256((str(FILM)+edition).encode()).hexdigest()[:12]
        r=session.post(f"{BASE}/api/creation/scopes",json={"intentId":intent,"title":"白手套 V2 Ink V3 恐怖字效版" if edition == "ink-v3" else "白手套 V2 新版画布"},timeout=20)
        r.raise_for_status(); created=r.json().get("result",{})
        owner["scope_id"]=created.get("scopeId") or created.get("id") or ""
        if not owner["scope_id"]: raise RuntimeError("scope creation returned no scope id")
        state["scope_id"]=owner["scope_id"]; state["project_id"]=created.get("projectId") or ""
        print("Created a separate free-creation scope; existing project/canvas was not changed.")
    uploaded={a.get("sha256"):a for a in state["assets"] if a.get("sha256") and a.get("url")}
    for name,path,stage in selected:
        digest=sha(path); old=uploaded.get(digest) if args.resume else None
        if old:
            print(f"reuse {name} ({digest[:12]})")
            continue
        if not owner["scope_id"]: raise RuntimeError("Set --scope-id to the new canvas creation scope before uploading")
        scope=session.get(f"{BASE}/api/creation/scopes/{urllib.parse.quote(owner['scope_id'])}",timeout=20)
        scope.raise_for_status(); scope=scope.json().get("result",{})
        if owner["project_id"] and scope.get("projectId") != owner["project_id"]:
            raise RuntimeError("scope project does not match requested project; refusing cross-scope upload")
        mime=mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        q=urllib.parse.urlencode({"scopeId":scope["scopeId"],"scopeRevision":scope["revision"],"scopeLease":scope["lease"],"projectId":scope.get("projectId") or ""})
        r=session.post(f"{BASE}/api/canvas/media?{q}",data=path.read_bytes(),headers={"Content-Type":mime},timeout=300)
        if r.status_code not in (200,201): raise RuntimeError(f"media upload failed for {name}: HTTP {r.status_code}")
        body=r.json(); result=body.get("result",body)
        url=result.get("content") or result.get("url") or result.get("mediaUrl") or result.get("path")
        if not url: raise RuntimeError("media API response did not include a usable URL")
        asset={"node_id":"wg-v2-"+digest[:16],"name":name,"title":name,"stage":stage,"path":str(path.relative_to(FILM)).replace("\\","/"),"sha256":digest,"bytes":path.stat().st_size,"mime":mime,"url":urllib.parse.urljoin(BASE+"/",url),"uploaded_at":datetime.now(timezone.utc).isoformat()}
        state["assets"]=[a for a in state["assets"] if a.get("sha256")!=digest]+[asset]
        uploaded[digest]=asset
        state["input_hashes"][str(path.relative_to(FILM)).replace("\\","/")]=digest
        print(f"uploaded {name} ({digest[:12]})")
    state["scope_id"]=owner["scope_id"] or state.get("scope_id","")
    state["project_id"]=owner["project_id"] or state.get("project_id","")
    state["canvas_project_id"]=owner["canvas_project_id"] or state.get("canvas_project_id","")
    state["updated_at"]=datetime.now(timezone.utc).isoformat()
    note_path=FILM/("productionnote-ink-v3-hero.md" if args.stage == "final-ink-v3-hero" else "productionnote-ink-v3.md" if args.stage == "final-ink-v3" else "productionnote.md")
    if note_path.is_file(): state["production_note"]=note_path.read_text(encoding="utf-8")
    state["assets"].sort(key=lambda a:(a.get("stage",""),a.get("name","")))
    export_path = args.state.with_name("canvas-ink-v3-hero-export.json" if args.stage == "final-ink-v3-hero" else "canvas-ink-v3-export.json" if args.stage == "final-ink-v3" else "canvas-v2-export.json")
    export_path.parent.mkdir(parents=True,exist_ok=True)
    args.state.parent.mkdir(parents=True,exist_ok=True)
    args.state.write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    export={"format":"dazhi-canvas-media-import-v1","title":"白手套 V2 Ink V3 大字强化版" if args.stage == "final-ink-v3-hero" else "白手套 V2 Ink V3 恐怖字效版" if args.stage == "final-ink-v3" else "白手套 V2 新版画布","owner":{k:v for k,v in state.items() if k in ("scope_id","project_id","canvas_project_id")},"generated_at":state["updated_at"],"nodes":make_nodes(state,owner),"assets":state["assets"],"note":"Import through the normal canvas UI. This file is not a direct browser-store mutation."}
    export_path.write_text(json.dumps(export,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Wrote {export_path} with {len(export['nodes'])} nodes; no browser-local canvas data was modified.")
    return 0

if __name__=="__main__":
    try: raise SystemExit(main())
    except (requests.RequestException,KeyError,ValueError,RuntimeError) as e:
        print(f"ERROR: {e}",file=sys.stderr); raise SystemExit(1)
