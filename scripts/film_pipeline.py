#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
影视长视频生产流水线（Skill 驱动）：
  项目配置 project.json → 4K 首尾关键帧（火龙 GPT-Image-2.6）→ MiniMax H3 提示词与多段生成
  → ffmpeg 拼接 → 4K 成片。

用法（项目根目录）：
  .venv/Scripts/python.exe scripts/film_pipeline.py keyframes --project white-gloves [--workers 3]
  .venv/Scripts/python.exe scripts/film_pipeline.py videos --project white-gloves [--only s01,s02]
  .venv/Scripts/python.exe scripts/film_pipeline.py assemble --project white-gloves
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hualong_image import generate_image, load_cfg  # noqa: E402

H3_CLOUD = ROOT / "vendor/MiniMax-H3-Cloud/plugins/minimax-h3-cloud/runtime/scripts/h3-cloud.mjs"
H3_CONFIG = ROOT / "config/minimax-h3-cloud/config.json"
FFMPEG = ROOT / "vendor/DazhiApp/app/resources/ffmpeg/bin/ffmpeg.exe"
FFPROBE = ROOT / "vendor/DazhiApp/app/resources/ffmpeg/bin/ffprobe.exe"


def load_project(pid):
    path = ROOT / "data" / "film-projects" / pid / "project.json"
    return path, json.loads(path.read_text(encoding="utf-8"))


def h3_env():
    scripts = ROOT / ".venv" / "Scripts"
    env = dict(os.environ)
    env.update({
        "COMPSHARE_CONFIG_FILE": str(ROOT / "config/compshare/config.json"),
        "XDG_CONFIG_HOME": str(ROOT / "config"),
        "XDG_DATA_HOME": str(ROOT / "data"),
        "XDG_STATE_HOME": str(ROOT / "state"),
        "COMPSHARE_CLI_PATH": str(scripts / "compshare.exe"),
        "MINIMAX_H3_SSH_ASKPASS_PATH": str(scripts / "compshare-ssh-askpass.exe"),
        "MINIMAX_H3_COMFY_USER_DIR": str(ROOT / "config/comfyui-user"),
        "PATH": str(scripts) + os.pathsep + env.get("PATH", ""),
    })
    return env


def cmd_keyframes(args, project_path, project):
    base = project_path.parent
    kdir = base / "keyframes"
    kdir.mkdir(parents=True, exist_ok=True)
    refs_map = {k: str(ROOT / v) for k, v in project.get("refs", {}).items()}
    img_cfg = project.get("image", {})
    model = img_cfg.get("model", "gpt-image-2.6-free")
    size = img_cfg.get("size", "4096x2304")
    workers = args.workers or img_cfg.get("workers", 3)
    tasks = []
    for seg in project["segments"]:
        sid = seg["id"]
        if args.only and sid not in args.only.split(","):
            continue
        for which, prompt_key, ref_key in (("first", "start_prompt", "start"), ("last", "end_prompt", "end")):
            prompt = (seg.get(prompt_key) or "").strip()
            if not prompt:
                continue
            out = kdir / f"{sid}_{which}.png"
            if args.resume and out.exists() and out.stat().st_size > 10000:
                print(f"[skip] {out.name} exists")
                continue
            tasks.append((sid, which, prompt, out, [refs_map[x] for x in seg.get("refs", {}).get(ref_key, []) if x in refs_map]))
    print(f"keyframe tasks: {len(tasks)} (model={model}, size={size}, workers={workers})", flush=True)
    cfg = load_cfg()
    results = []

    def one(t):
        sid, which, prompt, out, refs = t
        r = generate_image(prompt=prompt, output=str(out), model=model, size=size, refs=refs, cfg=cfg)
        return sid, which, r

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(one, t) for t in tasks]
        for fut in as_completed(futs):
            try:
                sid, which, r = fut.result()
                results.append({"segment": sid, "which": which, **r})
                print(f"[ok] {sid}_{which} {r['bytes']} bytes {r['elapsed']}s refs={r['refs']}", flush=True)
            except Exception as e:
                print(f"[fail] {e}", flush=True)
                results.append({"error": str(e)})
    manifest = kdir / "manifest.json"
    old = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else []
    manifest.write_text(json.dumps(old + results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    failures = [r for r in results if r.get("error")]
    print(f"done: ok={len(results)-len(failures)} fail={len(failures)}")
    return 0 if not failures else 1


def find_first_mp4(folder):
    files = sorted(Path(folder).rglob("*.mp4"))
    return files[0] if files else None


def cmd_videos(args, project_path, project):
    keep_session = bool(getattr(args, "keep_session", False))
    base = project_path.parent
    pdir = base / "prompts"
    cdir = base / "clips"
    pdir.mkdir(parents=True, exist_ok=True)
    cdir.mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(",")) if args.only else None
    man = {s["id"]: s for s in project["segments"]}
    manifest_path = cdir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    for seg in project["segments"]:
        sid = seg["id"]
        if only and sid not in only:
            continue
        if args.resume and sid in manifest and manifest[sid].get("video") and Path(manifest[sid]["video"]).exists():
            print(f"[skip] {sid} already generated", flush=True)
            continue
        prompt_file = pdir / f"{sid}.txt"
        prompt_file.write_text(seg["prompt"].strip() + "\n", encoding="utf-8")
        out_dir = cdir / sid
        out_dir.mkdir(parents=True, exist_ok=True)
        k_first = base / "keyframes" / f"{sid}_first.png"
        k_last = base / "keyframes" / f"{sid}_last.png"
        vcfg = project.get("video", {})
        cmd = [
            str(ROOT / "vendor/DazhiApp/app/resources/runtime/node.exe"),
            str(H3_CLOUD), "generate", "--config", str(H3_CONFIG),
            "--aspect-ratio", vcfg.get("aspect_ratio", "16:9"),
            "--duration-seconds", str(seg["duration"]),
            "--megapixels", str(vcfg.get("megapixels", 0.98)),
            "--prompt-file", str(prompt_file),
            "--output-dir", str(out_dir),
            "--timeout-seconds", "1500", "--poll-seconds", "5",
        ]
        if keep_session:
            cmd.append("--keep-running")
        if k_first.exists() and k_first.stat().st_size > 10000:
            cmd += ["--first-frame-image", str(k_first)]
        if k_last.exists() and k_last.stat().st_size > 10000:
            cmd += ["--last-frame-image", str(k_last)]
        log_file = ROOT / "logs" / f"film-{project['id']}-{sid}.log"
        log_file.parent.mkdir(exist_ok=True)
        print(f"[video] {sid} {seg['duration']}s start (first={k_first.exists()}, last={k_last.exists()})", flush=True)
        t0 = time.time()
        rc = 1
        for attempt in range(1, 31):
            with open(log_file, "a" if attempt > 1 else "w", encoding="utf-8", errors="replace") as lf:
                if attempt > 1:
                    lf.write("\\n===== retry " + str(attempt) + " =====\\n")
                proc = subprocess.Popen(cmd, cwd=str(ROOT), env=h3_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
                last_emit = 0
                for line in proc.stdout:
                    lf.write(line)
                    lf.flush()
                    if time.time() - last_emit > 10:
                        print(f"  [{sid}] {line.strip()[:160]}", flush=True)
                        last_emit = time.time()
                rc = proc.wait()
            log_text = log_file.read_text(encoding="utf-8", errors="replace")
            if rc == 0:
                break
            if "226604" in log_text or "out of resources" in log_text:
                print(f"[retry] {sid} GPU out of resources, attempt {attempt}/30; wait 20s", flush=True)
                time.sleep(20)
                continue
            break
        video = find_first_mp4(out_dir) if rc == 0 else None
        manifest[sid] = {"rc": rc, "elapsed": round(time.time() - t0, 1), "video": str(video) if video else None, "log": str(log_file)}
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if rc != 0 or not video:
            print(f"[fail] {sid} rc={rc}; see {log_file}", flush=True)
            if keep_session:
                subprocess.run([str(ROOT / "vendor/DazhiApp/app/resources/runtime/node.exe"), str(H3_CLOUD), "stop", "--yes", "--config", str(H3_CONFIG)], cwd=str(ROOT), env=h3_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return 1
        print(f"[ok] {sid} -> {video} ({round(time.time()-t0,1)}s)", flush=True)
    if keep_session:
        print("[session] stopping cloud instance after batch", flush=True)
        subprocess.run([str(ROOT / "vendor/DazhiApp/app/resources/runtime/node.exe"), str(H3_CLOUD), "stop", "--yes", "--config", str(H3_CONFIG)], cwd=str(ROOT), env=h3_env())
    return 0


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run(cmd, check=True, **kw)


def make_title_clip(path, tmp_dir):
    """生成 2 秒黑底白字片名《白手套》."""
    font = None
    for cand in [r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc"]:
        if os.path.exists(cand):
            font = cand
            break
    tmp_dir.mkdir(parents=True, exist_ok=True)
    if font:
        font_esc = font.replace("\\", "/").replace(":", "\:")
        vf = f"drawtext=fontfile='{font_esc}':text='白手套':fontcolor=white@0.92:fontsize=220:x=(w-text_w)/2:y=(h-text_h)/2-40:alpha='if(lt(t,0.4),t/0.4,if(lt(t,1.6),1,max(0,(2-t)/0.4)))',drawtext=fontfile='{font_esc}':text='THE WHITE GLOVES':fontcolor=white@0.55:fontsize=58:x=(w-text_w)/2:y=h/2+220"
    else:
        vf = "null"
    run([
        str(FFMPEG), "-y", "-f", "lavfi", "-i", "color=c=black:s=3840x2160:r=24:d=2",
        "-f", "lavfi", "-i", "anullsrc=r=32000:cl=stereo:d=2",
        "-vf", vf, "-t", "2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", str(path),
    ])


def cmd_assemble(args, project_path, project):
    base = project_path.parent
    cdir = base / "clips"
    out_dir = base / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    clips = []
    for seg in project["segments"]:
        sid = seg["id"]
        v = find_first_mp4(cdir / sid)
        if not v:
            raise SystemExit(f"缺少片段 {sid} 的成片，请先运行 videos")
        clips.append(v)
    title = out_dir / "_title_card.mp4"
    make_title_clip(title, out_dir / "_tmp")
    clips.append(title)
    concat_list = out_dir / "concat.txt"
    concat_list.write_text("".join(f"file '{str(p).replace(chr(92), '/')}'\n" for p in clips), encoding="utf-8")
    out = out_dir / f"{project['id']}-4k.mp4"
    # 先拼接并统一到 4K 16:9（H3 原生约 1MP，用 lanczos 升采样至 4K，保持 24fps）
    run([
        str(FFMPEG), "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-vf", "scale=3840:2160:flags=lanczos,unsharp=5:5:0.35:5:5:0.0,setsar=1",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "32000",
        "-movflags", "+faststart", str(out),
    ])
    print("assembled:", out, out.stat().st_size, "bytes", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["keyframes", "videos", "assemble"])
    ap.add_argument("--project", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--keep-session", action="store_true", help="批次内复用同一云实例，批次结束/失败时显式 stop")
    args = ap.parse_args()
    project_path, project = load_project(args.project)
    if args.action == "keyframes":
        rc = cmd_keyframes(args, project_path, project)
    elif args.action == "videos":
        rc = cmd_videos(args, project_path, project)
    else:
        rc = cmd_assemble(args, project_path, project)
    raise SystemExit(rc)


if __name__ == "__main__":
    main()
