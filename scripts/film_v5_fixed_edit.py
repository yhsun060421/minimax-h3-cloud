#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《白手套》V5 修订版（第三轮最终修缮）：
在原 V5 上按用户时间码剪除 bug 镜头/暖色帧/单调镜头并加转场，裁剪双左手；
本轮追加：1:09 男主进场桥段稍放慢（保持总时间线不变）、1:17 霓虹单帧闪帧替换、
删除 2:07–2:13 警员镜头并加长与 G24 的衔接转场。
产出固定项目目录 data/film-projects/white-gloves-v5-fixed/ 下的 base_picture.mp4、
diegetic_audio.wav、tmp/edit_meta.json；旧 V5 原片保持不变。
"""
from __future__ import annotations
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/film-projects/white-gloves-v5"
DST = ROOT / "data/film-projects/white-gloves-v5-fixed"
FFMPEG = str((ROOT / "tools/ffmpeg/bin/ffmpeg.exe").resolve())
FFPROBE = str((ROOT / "tools/ffmpeg/bin/ffprobe.exe").resolve())
FPS = 24
T_FRAMES = 8

# 原 V5 185s 时间线上保留片段（秒）；s05 内部含上移裁剪、1:09 桥段慢放、1:17 闪帧替换
SEGMENTS = [
    ("s01", 0.0, 14.0, None),      # G01,b01,G02,b02；删 14-21 G03+b03（捂眼 bug）
    ("s02", 21.0, 34.0, None),     # G04,b04,G05；删 34-36 b05 暖色调过渡
    ("s03", 36.0, 52.0, None),     # G06,b06,G07；删 52-62 G08+b08（手摊开单调+“林默”台词）
    ("s04", 62.0, 67.0, None),     # G09；删 67-69 b09（猫异常帧所在过渡）
    ("s05", 69.0, 118.0, "crop_12"),  # G10..b16；1:09 桥段慢放，1:17 闪帧删除
    ("s06", 128.0, 145.0, None),   # G18,b18,G19；删 118-128 G17+b17（双手拿笔单调）
    ("s07", 155.0, 170.0, None),   # G21,b21,G22,b22；删 145-155 “放开我”bug，删 170-177 G23 警员镜头
    ("s08", 179.0, 185.0, None),   # G24；删 177-179 b23（手部跳位镜头）
]
XFADES = ["dissolve", "fade", "smoothleft", "fade", "zoomin", "dissolve", "fade"]
# 每个相邻片段转场的帧数（前 6 个 8 帧；s07->s08 放慢为 32 帧≈1.33s，且仍对齐 180BPM 8 帧网格）
TRANSITION_FRAMES = [8, 8, 8, 8, 8, 8, 32]


def frame_count(path: Path) -> int:
    r = subprocess.run([FFPROBE, "-v", "error", "-count_frames", "-select_streams", "v:0",
                        "-show_entries", "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(path)],
                       capture_output=True, text=True)
    return int(r.stdout.strip())


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd))[:1000] + "\n" + (r.stderr or r.stdout)[-1500:])
    return r


def extract_part(src: Path, outp: Path, a: float, b: float, vf: str, frames: int):
    run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{a:.6f}", "-t", f"{b-a:.6f}",
         "-i", str(src), "-vf", ",".join([vf, "fps=24"]), "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-r", "24",
         "-pix_fmt", "yuv420p", "-frames:v", str(frames), str(outp)])


def build_s05(src_base: Path, tmp: Path) -> Path:
    """s05 原 69..118 连续 1176 帧：
    - 78..83 裁剪（去下方多余左手）
    - 1:09 进场：剪掉 G13 尾部 10 帧静默，将 b13 原 48 帧慢放到 58 帧，总时长不变
    - 1:17 闪帧在整段完成后统一替换（保持帧序）
    """
    parts = []
    # 69..78: 216 frames
    p = tmp / "s05_p0.mp4"; extract_part(src_base, p, 69.0, 78.0, "format=yuv420p", 216); parts.append(p)
    # 78..83: 120 frames, crop bottom extra hand
    p = tmp / "s05_p1.mp4"; extract_part(src_base, p, 78.0, 83.0, "crop=720:405:560:0,scale=1280:720", 120); parts.append(p)
    # 83..89.583333: 158 frames (G13 tail trimmed 10 frames)
    p = tmp / "s05_p2.mp4"; extract_part(src_base, p, 83.0, 89.583333333, "format=yuv420p", 158); parts.append(p)
    # 90..92 (b13) 48 frames -> 58 frames slow (factor 58/48), keep same end time
    p = tmp / "s05_p3.mp4"
    run([FFMPEG, "-y", "-loglevel", "error", "-ss", "90.000000", "-t", "2.000000", "-i", str(src_base),
         "-vf", "setpts=PTS*58/48,fps=24", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
         "-r", "24", "-pix_fmt", "yuv420p", "-frames:v", "58", str(p)])
    parts.append(p)
    # 92..118: 624 frames
    p = tmp / "s05_p4.mp4"; extract_part(src_base, p, 92.0, 118.0, "format=yuv420p", 624); parts.append(p)
    concat = tmp / "s05_concat.txt"
    concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    outp = tmp / "s05.mp4"
    run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-r", "24", "-pix_fmt", "yuv420p",
         "-frames:v", "1176", str(outp)])
    return outp


def fix_neon_frame(path: Path):
    """删除新时间线 1:17（77.458–77.625s，frame 1859–1863）的街道红蓝霓虹闪帧：
    以黑场覆盖这 5 帧，保留帧数/音频/字幕时间不变，桥段由渐暗直接切入下一镜。"""
    tmp = path.with_name("base_picture_neonfix.mp4")
    vf = "drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(n,1859,1863)'"
    run([FFMPEG, "-y", "-loglevel", "error", "-i", str(path), "-vf", vf,
         "-r", "24", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", str(tmp)])
    n = frame_count(tmp)
    if n != frame_count(path):
        raise RuntimeError(f"neon fix frame count {n} != {frame_count(path)}")
    tmp.replace(path)
    print("neon flicker frames 1859-1863 covered with black; frames", n)


def build_video():
    tmp = DST / "tmp" / "edit"
    tmp.mkdir(parents=True, exist_ok=True)
    src_base = SRC / "output/base_picture.mp4"
    seg_files = []
    for name, a, b, mode in SEGMENTS:
        if name == "s05":
            seg_files.append(build_s05(src_base, tmp))
            continue
        nframes = round((b - a) * FPS)
        outp = tmp / f"{name}.mp4"
        extract_part(src_base, outp, a, b, "format=yuv420p", nframes)
        seg_files.append(outp)
    lens = []
    for (name, a, b, _), f in zip(SEGMENTS, seg_files):
        n = frame_count(f)
        exp = round((b - a) * FPS)
        print(f"{name}: {n} frames (expected {exp})")
        if n != exp:
            raise RuntimeError(f"{name} frame mismatch {n}!={exp}")
        lens.append(n)
    cmd = [FFMPEG, "-y", "-loglevel", "error"]
    for f in seg_files:
        cmd += ["-i", str(f)]
    fc = []
    cur = "[0:v]"
    cur_len = lens[0]
    for i in range(1, len(seg_files)):
        tf = TRANSITION_FRAMES[i - 1]
        off = (cur_len - tf) / FPS
        tr = XFADES[i - 1]
        outlab = f"[vx{i}]"
        fc.append(f"{cur}[{i}:v]xfade=transition={tr}:duration={tf/FPS:.6f}:offset={off:.6f}{outlab}")
        cur = outlab
        cur_len = cur_len + lens[i] - tf
    out = DST / "output/base_picture.mp4"
    cmd += ["-filter_complex", ";".join(fc), "-map", cur, "-c:v", "libx264", "-preset", "medium",
            "-crf", "18", "-pix_fmt", "yuv420p", "-r", "24", "-frames:v", str(cur_len),
            "-movflags", "+faststart", str(out)]
    run(cmd)
    fix_neon_frame(out)
    final_frames = frame_count(out)
    print("edited base frames", final_frames, "duration", final_frames / FPS)
    if final_frames != cur_len:
        raise RuntimeError(f"edited frame mismatch {final_frames}!={cur_len}")
    return lens


def build_diegetic_audio():
    tmp = DST / "tmp" / "edit"
    audio_blocks = [(a, b) for _, a, b, _ in SEGMENTS]
    seg_files = []
    for i, (a, b) in enumerate(audio_blocks):
        p = tmp / f"a{i}.wav"
        run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{a:.6f}", "-t", f"{b-a:.6f}",
             "-i", str(SRC / "output/diegetic_audio.wav"), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(p)])
        p2 = tmp / f"a{i}_trim.wav"
        run([FFMPEG, "-y", "-loglevel", "error", "-i", str(p), "-af", f"atrim=duration={b-a:.6f}",
             "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(p2)])
        seg_files.append(p2)
    cmd = [FFMPEG, "-y", "-loglevel", "error"]
    for f in seg_files:
        cmd += ["-i", str(f)]
    fc = []
    cur = "[0:a]"
    for i in range(1, len(seg_files)):
        tf = TRANSITION_FRAMES[i - 1]
        outlab = f"[ax{i}]"
        fc.append(f"{cur}[{i}:a]acrossfade=d={tf/FPS:.6f}:c1=tri:c2=tri{outlab}")
        cur = outlab
    out = DST / "output/diegetic_audio.wav"
    cmd += ["-filter_complex", ";".join(fc), "-map", cur, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out)]
    run(cmd)
    (DST / "audio/stems").mkdir(parents=True, exist_ok=True)
    import shutil
    shutil.copy2(out, DST / "audio/diegetic.wav")
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                       capture_output=True, text=True)
    print("diegetic audio duration", r.stdout.strip())
    return float(r.stdout.strip())


def main():
    for d in ["output", "audio/stems", "text", "tmp"]:
        (DST / d).mkdir(parents=True, exist_ok=True)
    lens = build_video()
    adur = build_diegetic_audio()
    total_frames = frame_count(DST / "output/base_picture.mp4")
    total_sec = total_frames / FPS
    meta = {"segments": SEGMENTS, "xfades": XFADES,
            "transition_frames": T_FRAMES, "transition_frames_list": TRANSITION_FRAMES,
            "raw_segment_frames": lens, "total_frames": total_frames, "total_seconds": total_sec,
            "diegetic_duration": adur,
            "special_edits": {
                "s05_entry_slow": "1:09 b13 原 48 帧慢放为 58 帧；G13 尾部剪 10 帧；s05 总长不变",
                "neon_frame_removed": "新时间线 frame 1859-1863（77.46-77.63s）红蓝霓虹街景闪帧以黑场覆盖，保留 3160 帧",
                "g23_removed": "删除原 170-177s G23 警员镜头；s07 结束于 170s；s07->s08 转场 32 帧（1.333s）",
            }}
    (DST / "tmp/edit_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
