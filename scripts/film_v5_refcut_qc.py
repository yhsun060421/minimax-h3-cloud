#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V5 参考旁白融合版 QC 与清单。"""
import hashlib, json, re, subprocess
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DST = ROOT / "data/film-projects/white-gloves-v5-refcut"
FIX = ROOT / "data/film-projects/white-gloves-v5-fixed"
OUT = DST / "output/white-gloves-v5-refcut.mp4"
FF = str((ROOT / "tools/ffmpeg/bin/ffmpeg.exe").resolve())
FFP = str(Path(FF).with_name("ffprobe.exe"))

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(c): return subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace")

info = json.loads(run([FFP, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(OUT)]).stdout)
vs = next(s for s in info["streams"] if s["codec_type"] == "video")
aud = next(s for s in info["streams"] if s["codec_type"] == "audio")
frames = int(run([FFP, "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(OUT)]).stdout.strip())
r = run([FF, "-hide_banner", "-i", str(OUT), "-vn", "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"])
ln = json.loads(list(re.finditer(r'\{\s*"input_i"\s*:\s*"[^"]+".*?\n\}', r.stderr, re.S))[-1].group())
def frame_mean(t):
    raw = subprocess.check_output([FF, "-v", "error", "-ss", f"{t:.3f}", "-i", str(OUT), "-frames:v", "1", "-vf", "scale=160:90", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    return round(float(np.frombuffer(raw, np.uint8).astype(float).mean()), 1)
means = {"129.50": frame_mean(129.5), "129.63": frame_mean(129.63), "129.75": frame_mean(129.75), "130.00": frame_mean(130.0)}
cues = json.loads((DST / "tmp/added_cues.json").read_text(encoding="utf-8"))
existing = json.loads((FIX / "text/text_cues.json").read_text(encoding="utf-8"))
overlaps = []
for c in cues:
    for e in existing:
        if c["start"] < e["end"] and e["start"] < c["end"]:
            overlaps.append((c["id"], e["id"], round(max(c["start"], e["start"]), 3), round(min(c["end"], e["end"]), 3)))
nr = json.loads((DST / "output/narration_report.json").read_text(encoding="utf-8"))
audio_over = []
for i in range(len(nr["lines"]) - 1):
    if nr["lines"][i]["end"] > nr["lines"][i + 1]["start"]:
        audio_over.append((nr["lines"][i]["id"], nr["lines"][i + 1]["id"]))
loud_ok = abs(float(ln["input_i"]) + 14) <= 1 and float(ln["input_tp"]) <= -1
auto_ok = frames == 3236 and vs["width"] == 1280 and vs["height"] == 720 and not overlaps and not audio_over and loud_ok
qc = {
    "project": "white-gloves-v5-refcut", "status": "INCOMPLETE",
    "automated_status": "PASS" if auto_ok else "FAIL",
    "checks": {
        "final": {"path": str(OUT), "sha256": sha(OUT), "bytes": OUT.stat().st_size, "width": vs["width"], "height": vs["height"],
                  "fps": vs["avg_frame_rate"], "frames": frames, "duration": float(info["format"]["duration"]),
                  "audio": {"codec": aud["codec_name"], "sample_rate": aud["sample_rate"], "channels": aud["channels"]}},
        "loudness": {"input_i_lufs": float(ln["input_i"]), "input_tp_dbtp": float(ln["input_tp"]),
                     "target": "-14 LUFS / -1 dBTP", "note": "整体 -0.8dB（含增大后的林默同音量旁白与闷响）以压低真峰值；参考片尾音频按其源 MP4 内容直接使用"},
        "added_subtitles": {"count": len(cues), "cues": cues, "overlaps_with_existing_v5_cues": overlaps},
        "narration_audio": {"clips": len(nr["lines"]), "overlaps": audio_over, "report": "output/narration_report.json"},
        "ending": {"cut_frame": 3112, "cut_seconds": 129.666667, "coming_frames": 42, "title_frames": 82, "total_frames": frames,
                   "cut_frame_rgb_means": means, "ending_audio_source": "reference.mp4 98.9-104.0667s"},
        "subtitle_style": {"chinese_font": "NotoSerifSC-VF Medium 35px tracking 2px (720p)", "english_font": "Times New Roman Italic 21px",
                           "position": "bottom center", "reference_font_match": "calibrated to reference 1080p subtitle metrics"},
    },
    "manual_pending": ["旁白听感与情绪一致性复核", "新增中英文字幕与画面剧情一致性复核", "字幕字体与参考视频一致性人工复核",
                       "片尾转场与 BGM 戛然而止听感复核", "参考片尾镜头比例/色彩观感复核"],
}
(DST / "output/qc_report.json").write_text(json.dumps(qc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
manifest = {"schema": "white-gloves-v5-refcut-v1", "output": {"path": str(OUT), "sha256": sha(OUT), "bytes": OUT.stat().st_size},
            "inputs": {"v5_fixed_final": {"path": str(FIX / "output/white-gloves-v5-fixed.mp4"), "sha256": sha(FIX / "output/white-gloves-v5-fixed.mp4")},
                       "v5_fixed_mix": {"path": str(FIX / "audio/mix.wav"), "sha256": sha(FIX / "audio/mix.wav")},
                       "reference": {"path": str(DST / "input/reference.mp4"), "sha256": sha(DST / "input/reference.mp4")},
                       "builder_script": {"path": str(ROOT / "scripts/film_v5_refcut_build.py"), "sha256": sha(ROOT / "scripts/film_v5_refcut_build.py")},
                       "qc_script": {"path": str(Path(__file__).resolve()), "sha256": sha(Path(__file__).resolve())}},
            "narration_voice": "multi_male_xuanyijieshuo_v3_uranus_bigtts", "total_frames": frames, "duration_seconds": 134.833333}
(DST / "output/white-gloves-v5-refcut.mp4.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("status", qc["automated_status"], "frames", frames, "loudness", qc["checks"]["loudness"], "overlaps", overlaps, "audio_over", audio_over)
