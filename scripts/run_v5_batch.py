#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《白手套》V5 HappyWan 批量流水线（可持久化后台运行、断点续跑、失败重试）。

流程：shots(24) -> boundaries -> bridges(23) -> assemble-picture -> audio mix -> overlay -> compose -> qc。
- 每段生成后立即原子写入 manifest；重复运行跳过已完成且依赖未变的片段。
- 云端任务并发可调（--workers），本地逐段预处理为 1280x720 / 24fps，短镜裁切到目标帧数。
- HappyWan 原生音轨全部丢弃；成片使用 V5 后期统一配音、环境声、SFX 与小提琴配乐。
- 所有产物仅写入 data/film-projects/white-gloves-v5/ 与项目 logs/、tmp/。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

import film_v2_core as core  # 只读复用 normalize_shot / extract_boundary / probe_frames 等
from film_v5_happywan import HappyWanClient, HappyWanError, generate_one, probe_video, sha_file, atomic_json

BASE = ROOT / "data/film-projects/white-gloves-v5"
PY = sys.executable
FFMPEG = ROOT / "tools/ffmpeg/bin/ffmpeg.exe"
FFPROBE = ROOT / "tools/ffmpeg/bin/ffprobe.exe"
LOG_PATH = ROOT / "logs/film-v5-batch.log"
TARGET_W, TARGET_H = 1280, 720
BRIDGE_CLIP_FRAMES = 50  # 2.0833s；assemble 再 trim head=1/tail=1 -> 48 帧 = 2.0s
MANIFEST_LOCK = threading.Lock()


def log(msg: str):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def load_project():
    return json.loads((BASE / "project.json").read_text(encoding="utf-8"))


def ffprobe_meta(path: Path) -> dict:
    r = subprocess.run([str(FFPROBE), "-v", "error", "-select_streams", "v:0", "-count_frames",
                        "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames,nb_frames,duration:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"ffprobe 失败：{r.stderr[-200:]}")
    j = json.loads(r.stdout)
    st = j["streams"][0]
    fps_raw = st.get("r_frame_rate", "0/1")
    try:
        a, b = fps_raw.split("/")
        fps = float(a) / float(b) if float(b) else 0.0
    except Exception:
        fps = 0.0
    frames = int(st.get("nb_read_frames") or st.get("nb_frames") or 0)
    return {"width": int(st.get("width") or 0), "height": int(st.get("height") or 0),
            "fps": fps, "frames": frames, "duration": float(j.get("format", {}).get("duration") or 0)}


def clip_ok(path: Path, expected_frames: int) -> bool:
    if not path.is_file() or path.stat().st_size < 10000:
        return False
    try:
        m = ffprobe_meta(path)
        return m["width"] == TARGET_W and m["height"] == TARGET_H and abs(m["fps"] - 24) < 0.01 and m["frames"] == expected_frames
    except Exception:
        return False


def preprocess_clip(raw: Path, out: Path, frames: int) -> dict:
    """把 HappyWan 1280x720 60fps 原始片段处理成精确帧数的 24fps 无声片段。"""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".part.mp4")
    vf = (f"fps=24,scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=increase,"
          f"crop={TARGET_W}:{TARGET_H},setsar=1,format=yuv420p")
    cmd = [str(FFMPEG), "-y", "-v", "error", "-i", str(raw), "-vf", vf, "-frames:v", str(frames), "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-r", "24", "-movflags", "+faststart", str(tmp)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"本地裁切/转码失败：{r.stderr[-500:]}")
    m = ffprobe_meta(tmp)
    if m["frames"] != frames or m["width"] != TARGET_W or m["height"] != TARGET_H or abs(m["fps"] - 24) > 0.01:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"预处理结果不合格：{m}，期望 {frames} 帧 {TARGET_W}x{TARGET_H}@24")
    tmp.replace(out)
    return {"frames": m["frames"], "width": m["width"], "height": m["height"], "fps": m["fps"],
            "duration": m["duration"], "sha256": sha_file(out), "bytes": out.stat().st_size}


def read_manifest(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def update_manifest(path: Path, key: str, entry: dict):
    with MANIFEST_LOCK:
        m = read_manifest(path)
        m[key] = entry
        atomic_json(path, m)


def run_pool(items: list, fn, workers: int, label: str):
    """并发执行任务；单个失败不影响其他任务。返回 (ok_ids, failed_ids)。"""
    ok, failed = [], []
    if workers <= 1:
        for it in items:
            try:
                fn(it)
                ok.append(it)
            except Exception as exc:
                failed.append(it)
                log(f"  [{label}] {getattr(it, 'get', lambda *_: it)('id', it)} 失败：{exc}")
        return ok, failed
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fn, it): it for it in items}
        for fut in as_completed(futs):
            it = futs[fut]
            try:
                fut.result()
                ok.append(it)
            except Exception as exc:
                failed.append(it)
                log(f"  [{label}] {getattr(it, 'get', lambda *_: it)('id', it)} 失败：{exc}")
    return ok, failed


# ---------------- 阶段 1：24 镜 ----------------
def stage_shots(workers: int, only: set[str] | None = None) -> int:
    p = load_project()
    segs = p["segments"]
    mf_path = BASE / "clips/manifest.json"
    manifest = read_manifest(mf_path)
    todo = []
    for seg in segs:
        sid = seg["id"]
        if only and sid not in only:
            continue
        prompt_path = BASE / seg["prompt_file"]
        prompt = prompt_path.read_text(encoding="utf-8")
        prompt_sha = core.hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        img = ROOT / seg["input_image"]
        img_sha = sha_file(img)
        planned_frames = int(round(float(seg["duration"]) * 24))
        out = BASE / seg["video"]
        ent = manifest.get(sid) or {}
        deps_ok = (ent.get("prompt_sha256") == prompt_sha and ent.get("input_image_sha256") == img_sha
                   and ent.get("planned_frames") == planned_frames)
        if deps_ok and clip_ok(out, planned_frames):
            log(f"[shots] 跳过已完成 {sid}")
            continue
        todo.append(seg)
    log(f"[shots] 待生成 {len(todo)} / {len(segs)}（并发 {workers}）")
    if not todo:
        return 0

    def work(seg):
        sid = seg["id"]
        prompt_path = BASE / seg["prompt_file"]
        prompt = prompt_path.read_text(encoding="utf-8")
        prompt_sha = core.hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        img = ROOT / seg["input_image"]
        img_sha = sha_file(img)
        planned_frames = int(round(float(seg["duration"]) * 24))
        outdir = BASE / "clips" / sid
        outdir.mkdir(parents=True, exist_ok=True)
        raw = outdir / "raw_happywan.mp4"
        out = outdir / "video.mp4"
        state = outdir / "state.json"
        base_entry = {"dependencies": {"prompt_sha256": prompt_sha, "input_image": seg["input_image"],
                                       "input_image_sha256": img_sha, "planned_frames": planned_frames,
                                       "api_duration": int(seg["generated_duration"]),
                                       "model": "HappyWan official", "resolution": "720p", "aspect_ratio": "16:9"},
                      "prompt_file": seg["prompt_file"], "prompt_sha256": prompt_sha,
                      "input_image": seg["input_image"], "input_image_sha256": img_sha,
                      "planned_frames": planned_frames, "duration": seg["duration"],
                      "generated_duration": int(seg["generated_duration"]), "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        last_err = None
        prev_state = read_manifest(state) if state.is_file() else {}
        prev_task_id = None
        if (prev_state.get("task_id") and prev_state.get("prompt_sha256") == prompt_sha
                and prev_state.get("input_image_sha256") == img_sha):
            prev_task_id = prev_state["task_id"]
        for attempt in range(1, 4):
            try:
                if raw.is_file() and raw.stat().st_size > 10000:
                    # 只复用与当前 prompt/输入一致的 raw
                    prev_raw_meta = prev_state
                    if prev_raw_meta.get("prompt_sha256") != prompt_sha or prev_raw_meta.get("input_image_sha256") != img_sha:
                        raw.unlink(missing_ok=True)
                if not (raw.is_file() and raw.stat().st_size > 10000):
                    client = HappyWanClient()
                    use_existing = prev_task_id if attempt == 1 else None
                    rec = generate_one(client, prompt, int(seg["generated_duration"]), raw,
                                       image_path=img, aspect_ratio="16:9", resolution="720p",
                                       poll_interval=15, max_wait=3600, log=log, state_path=state,
                                       existing_task_id=use_existing,
                                       existing_record=prev_state if use_existing else None)
                    raw_meta = dict(rec)
                else:
                    raw_meta = {"reused_raw": True, "output": str(raw.resolve()), "sha256": sha_file(raw),
                                "bytes": raw.stat().st_size, "probe": probe_video(raw)}
                meta = preprocess_clip(raw, out, planned_frames)
                entry = dict(base_entry)
                entry.update({"status": "done", "task_id": raw_meta.get("task_id"),
                              "raw": {"path": str(raw.relative_to(BASE)).replace("\\", "/"),
                                      "sha256": raw_meta.get("sha256"), "bytes": raw_meta.get("bytes"),
                                      "probe": raw_meta.get("probe")},
                              "output": {"path": seg["video"], "sha256": meta["sha256"], "bytes": meta["bytes"],
                                         "frames": meta["frames"], "width": meta["width"], "height": meta["height"],
                                         "fps": meta["fps"], "duration": meta["duration"]},
                              "elapsed_seconds": raw_meta.get("elapsed_seconds"),
                              "attempt": attempt})
                update_manifest(mf_path, sid, entry)
                log(f"[shots] 完成 {sid}：{meta['frames']} 帧 -> {seg['video']}")
                return
            except Exception as exc:
                last_err = exc
                log(f"[shots] {sid} 第 {attempt} 次尝试失败：{exc}")
                time.sleep(15 * attempt)
        raise RuntimeError(f"{sid} 多次尝试仍失败：{last_err}")

    ok, failed = run_pool(todo, work, workers, "shots")
    log(f"[shots] 本轮完成 {len(ok)}，失败 {len(failed)}")
    if failed:
        # 第二轮处理失败项（新客户端/新尝试）
        ok2, failed2 = run_pool(failed, work, workers, "shots-retry")
        log(f"[shots] 重试完成 {len(ok2)}，仍失败 {len(failed2)}")
        return 1 if failed2 else 0
    return 0


# ---------------- 阶段 2：真实边界帧 ----------------
def stage_boundaries() -> int:
    p = load_project()
    ok = True
    bdir = BASE / "frames/boundaries"
    bdir.mkdir(parents=True, exist_ok=True)
    for seg in p["segments"]:
        sid = seg["id"]
        src = BASE / seg["video"]
        if not src.is_file():
            log(f"[boundaries] 缺少片段 {sid}")
            ok = False
            continue
        try:
            norm = core.normalize_shot(src, BASE, seg, 24)
            for typ in ("first", "last"):
                out = bdir / f"{sid}_{typ}.png"
                meta_path = out.with_suffix(".json")
                if out.is_file() and meta_path.is_file():
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    if meta.get("source_sha256") == sha_file(norm) and meta.get("output_sha256") == sha_file(out):
                        continue
                core.extract_boundary(norm, out, typ)
            log(f"[boundaries] {sid} 首/尾边界帧就绪")
        except Exception as exc:
            ok = False
            log(f"[boundaries] {sid} 失败：{exc}")
    return 0 if ok else 1


# ---------------- 阶段 3：23 桥段 ----------------
def stage_bridges(workers: int, only: set[str] | None = None) -> int:
    p = load_project()
    bridges = p["bridges"]
    mf_path = BASE / "bridges/manifest.json"
    manifest = read_manifest(mf_path)
    todo = []
    for b in bridges:
        bid = b["id"]
        if only and bid not in only:
            continue
        prompt = (BASE / b["prompt_file"]).read_text(encoding="utf-8")
        prompt_sha = core.hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        img = BASE / b["input_image"]
        if not img.is_file():
            raise FileNotFoundError(f"桥段 {bid} 缺少输入尾帧：{img}")
        img_sha = sha_file(img)
        out = BASE / b["video"]
        ent = manifest.get(bid) or {}
        deps_ok = (ent.get("prompt_sha256") == prompt_sha and ent.get("input_image_sha256") == img_sha
                   and ent.get("planned_clip_frames") == BRIDGE_CLIP_FRAMES)
        if deps_ok and clip_ok(out, BRIDGE_CLIP_FRAMES):
            log(f"[bridges] 跳过已完成 {bid}")
            continue
        todo.append(b)
    log(f"[bridges] 待生成 {len(todo)} / {len(bridges)}（并发 {workers}）")
    if not todo:
        return 0

    def work(b):
        bid = b["id"]
        prompt = (BASE / b["prompt_file"]).read_text(encoding="utf-8")
        prompt_sha = core.hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        img = BASE / b["input_image"]
        img_sha = sha_file(img)
        outdir = BASE / "bridges" / bid
        outdir.mkdir(parents=True, exist_ok=True)
        raw = outdir / "raw_happywan.mp4"
        out = outdir / "video.mp4"
        state = outdir / "state.json"
        base_entry = {"dependencies": {"prompt_sha256": prompt_sha, "input_image": b["input_image"],
                                       "input_image_sha256": img_sha, "target_last_frame": b.get("target_last_frame"),
                                       "planned_clip_frames": BRIDGE_CLIP_FRAMES,
                                       "api_duration": 4, "model": "HappyWan official",
                                       "resolution": "720p", "aspect_ratio": "16:9"},
                      "prompt_file": b["prompt_file"], "prompt_sha256": prompt_sha,
                      "input_image": b["input_image"], "input_image_sha256": img_sha,
                      "planned_clip_frames": BRIDGE_CLIP_FRAMES, "duration": b["duration"],
                      "generated_duration": 4, "trim_frames": b.get("trim_frames", {"head": 1, "tail": 1}),
                      "api_image_input": "single_image_first_frame_only_verified",
                      "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        last_err = None
        prev_state = read_manifest(state) if state.is_file() else {}
        prev_task_id = None
        if (prev_state.get("task_id") and prev_state.get("prompt_sha256") == prompt_sha
                and prev_state.get("input_image_sha256") == img_sha):
            prev_task_id = prev_state["task_id"]
        for attempt in range(1, 4):
            try:
                if raw.is_file() and raw.stat().st_size > 10000:
                    prev_raw_meta = prev_state
                    if prev_raw_meta.get("prompt_sha256") != prompt_sha or prev_raw_meta.get("input_image_sha256") != img_sha:
                        raw.unlink(missing_ok=True)
                if not (raw.is_file() and raw.stat().st_size > 10000):
                    client = HappyWanClient()
                    use_existing = prev_task_id if attempt == 1 else None
                    rec = generate_one(client, prompt, 4, raw, image_path=img, aspect_ratio="16:9",
                                       resolution="720p", poll_interval=15, max_wait=3600, log=log,
                                       state_path=state, existing_task_id=use_existing,
                                       existing_record=prev_state if use_existing else None)
                    raw_meta = dict(rec)
                else:
                    raw_meta = {"reused_raw": True, "output": str(raw.resolve()), "sha256": sha_file(raw),
                                "bytes": raw.stat().st_size, "probe": probe_video(raw)}
                meta = preprocess_clip(raw, out, BRIDGE_CLIP_FRAMES)
                entry = dict(base_entry)
                entry.update({"status": "done", "task_id": raw_meta.get("task_id"),
                              "raw": {"path": str(raw.relative_to(BASE)).replace("\\", "/"),
                                      "sha256": raw_meta.get("sha256"), "bytes": raw_meta.get("bytes"),
                                      "probe": raw_meta.get("probe")},
                              "output": {"path": b["video"], "sha256": meta["sha256"], "bytes": meta["bytes"],
                                         "frames": meta["frames"], "width": meta["width"], "height": meta["height"],
                                         "fps": meta["fps"], "duration": meta["duration"]},
                              "elapsed_seconds": raw_meta.get("elapsed_seconds"),
                              "attempt": attempt})
                update_manifest(mf_path, bid, entry)
                log(f"[bridges] 完成 {bid}：{meta['frames']} 帧 -> {b['video']}")
                return
            except Exception as exc:
                last_err = exc
                log(f"[bridges] {bid} 第 {attempt} 次尝试失败：{exc}")
                time.sleep(15 * attempt)
        raise RuntimeError(f"{bid} 多次尝试仍失败：{last_err}")

    ok, failed = run_pool(todo, work, workers, "bridges")
    log(f"[bridges] 本轮完成 {len(ok)}，失败 {len(failed)}")
    if failed:
        ok2, failed2 = run_pool(failed, work, workers, "bridges-retry")
        log(f"[bridges] 重试完成 {len(ok2)}，仍失败 {len(failed2)}")
        return 1 if failed2 else 0
    return 0


# ---------------- 本地后期命令 ----------------
def run_cmd(args: list[str], name: str, log_to_file: bool = True) -> int:
    log(f"RUN {name}: " + " ".join(str(a) for a in args[:6]) + (" ..." if len(args) > 6 else ""))
    lf = ROOT / "logs" / f"film-v5-{name}.log"
    if log_to_file:
        with lf.open("a", encoding="utf-8") as f:
            rc = subprocess.call([PY] + args, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT)
    else:
        rc = subprocess.call([PY] + args, cwd=str(ROOT))
    log(f"{name} rc={rc}")
    return rc


def start_background(args: list[str], name: str):
    lf = ROOT / "logs" / f"film-v5-{name}.log"
    f = lf.open("a", encoding="utf-8")
    log(f"后台启动 {name} -> {lf.name}")
    proc = subprocess.Popen([PY] + args, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT)
    return proc, f


def stage_audio_prepare() -> int:
    return run_cmd(["scripts/film_v4_audio.py", "--project", "white-gloves-v5", "prepare"], "audio-prepare")


def stage_audio_mix() -> int:
    voice = str(BASE / "audio/dialogue.wav")
    return run_cmd(["scripts/film_v4_audio.py", "--project", "white-gloves-v5", "--voice", voice, "mix"], "mix")


def stage_overlay() -> int:
    return run_cmd(["scripts/film_v2_ink.py", "--project", "white-gloves-v5"], "overlay")


def stage_assemble() -> int:
    return run_cmd(["scripts/film_v2_core.py", "--project", "white-gloves-v5", "assemble-picture"], "assemble")


def stage_compose() -> int:
    return run_cmd([
        "scripts/film_v2_overlay.py", "compose", "--project", "white-gloves-v5",
        "--base", str(BASE / "output/base_picture.mp4"),
        "--overlay", str(BASE / "text/overlay/overlay_ink_v3_hero.mov"),
        "--audio", str(BASE / "audio/mix.wav"),
        "--output", str(BASE / "output/white-gloves-v5.mp4"),
        "--preset", "medium", "--crf", "18", "--threads", "8",
    ], "compose")


def stage_qc() -> int:
    return run_cmd(["scripts/film_v5_qc.py", "--project", "white-gloves-v5", "--allow-incomplete"], "qc")


def main(argv=None):
    ap = argparse.ArgumentParser(description="白手套 V5 HappyWan 批量流水线")
    ap.add_argument("--stage", default="all",
                    choices=["all", "shots", "boundaries", "bridges", "assemble", "audio-prepare", "audio-mix",
                             "overlay", "compose", "qc"])
    ap.add_argument("--workers", type=int, default=6, help="HappyWan 云端任务并发数（默认 6）")
    ap.add_argument("--only", default="", help="仅处理指定 id，逗号分隔（调试用）")
    args = ap.parse_args(argv)
    only = set(x.strip() for x in args.only.split(",") if x.strip()) or None
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log(f"=== V5 流水线启动 stage={args.stage} workers={args.workers} ===")
    t0 = time.time()

    bg = {}
    if args.stage == "all":
        # 并行提前启动：音频底稿、统一配音、Ink 透明层（不依赖云端生成）；已完成的跳过
        if not ((BASE / "audio/bgm.wav").is_file() and (BASE / "audio/beat_map.json").is_file()):
            bg["audio-prepare"] = start_background(["scripts/film_v4_audio.py", "--project", "white-gloves-v5", "prepare"], "audio-prepare")
        if not (BASE / "audio/dialogue.wav").is_file():
            bg["dialogue"] = start_background(["scripts/film_v5_dialogue.py", "--resume"], "dialogue")
        overlay_mov = BASE / "text/overlay/overlay_ink_v3_hero.mov"
        if not (overlay_mov.is_file() and overlay_mov.with_name(overlay_mov.name + ".manifest.json").is_file()):
            bg["overlay"] = start_background(["scripts/film_v2_ink.py", "--project", "white-gloves-v5"], "overlay")
        rc = stage_shots(args.workers, only)
        if rc != 0:
            log("shots 失败，保留已完成进度，可重跑 --stage shots")
            return 1
        rc = stage_boundaries()
        if rc != 0:
            log("boundaries 失败")
            return 1
        rc = stage_bridges(args.workers, only)
        if rc != 0:
            log("bridges 失败，保留已完成进度，可重跑 --stage bridges")
            return 1
        for name, (proc, fh) in bg.items():
            rc_bg = proc.wait()
            fh.close()
            log(f"后台任务 {name} rc={rc_bg}")
            if rc_bg != 0:
                log(f"后台任务 {name} 失败，详见 logs/film-v5-{name}.log")
                if name in ("audio-prepare", "overlay"):
                    return 1
        rc = stage_assemble()
        if rc != 0:
            return 1
        rc = stage_audio_mix()
        if rc != 0:
            return 1
        rc = stage_compose()
        if rc != 0:
            return 1
        rc = stage_qc()
        log(f"=== V5 流水线结束 rc={rc} 用时 {time.time() - t0:.0f}s ===")
        return rc
    elif args.stage == "shots":
        return stage_shots(args.workers, only)
    elif args.stage == "boundaries":
        return stage_boundaries()
    elif args.stage == "bridges":
        return stage_bridges(args.workers, only)
    elif args.stage == "assemble":
        return stage_assemble()
    elif args.stage == "audio-prepare":
        return stage_audio_prepare()
    elif args.stage == "audio-mix":
        return stage_audio_mix()
    elif args.stage == "overlay":
        return stage_overlay()
    elif args.stage == "compose":
        return stage_compose()
    elif args.stage == "qc":
        return stage_qc()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
