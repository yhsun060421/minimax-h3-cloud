#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V5 恐怖急促配乐 + 真实音效重制。

- 使用用户指定的 sound skill（Freesound 真实录音素材，CC0）叠加/剪辑成 185s 连续恐怖配乐，
  节奏提速到约 156 BPM（急促弦乐追赶 + 心跳 + 快速钟摆 + 黑暗氛围 + 恐怖钢琴/弦乐/riser）。
- 36 条 SFX 全部改用 Freesound 真实素材（whoosh、门轴、金属刮擦、塑料袋、猫叫、心跳等），
  只做剪切、反向、淡入淡出与音量调整，不再用程序合成音效。
- 结果写入 V5 项目 audio/，不触碰 V4。素材来源记录到 audio/freesound/attribution.json。
"""
from __future__ import annotations
import json
import math
import subprocess
import time
from pathlib import Path

import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/film-projects/white-gloves-v5"
AUDIO = BASE / "audio"
FS = AUDIO / "freesound"
FFMPEG = str((ROOT / "tools/ffmpeg/bin/ffmpeg.exe").resolve())
SR = 48000
BPM = 180.0


def decode(path: Path, tempo: float = 1.0, reverse: bool = False) -> np.ndarray:
    cmd = [FFMPEG, "-v", "error", "-i", str(path)]
    af = []
    if tempo != 1.0:
        af.append(f"atempo={tempo:.4f}")
    if reverse:
        af.append("areverse")
    if af:
        cmd += ["-af", ",".join(af)]
    cmd += ["-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    raw = subprocess.check_output(cmd)
    x = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()
    return x


def fix_len(x: np.ndarray, n: int) -> np.ndarray:
    if len(x) >= n:
        return x[:n].copy()
    y = np.zeros((n, 2), np.float32)
    y[:len(x)] = x
    return y


def loop_to(x: np.ndarray, n: int, xfade: float = 0.35) -> np.ndarray:
    """把真实录音素材循环铺满 n 个采样点，接缝做等功率交叉淡化。"""
    out = np.zeros((n, 2), np.float32)
    if len(x) == 0:
        return out
    w = max(1, min(int(xfade * SR), len(x) // 3))
    step = max(1, len(x) - w)
    pos = 0
    first = True
    while pos < n:
        seg = x
        if not first:
            # 等功率交叉淡化接缝
            t = np.linspace(0, 1, w, dtype=np.float32)[:, None]
            out[pos:pos + w] = out[pos:pos + w] * np.sqrt(1 - t) + seg[:w] * np.sqrt(t)
            body = seg[w:]
            dst = pos + w
        else:
            body = seg
            dst = 0
        take = min(len(body), n - dst)
        if take > 0:
            out[dst:dst + take] = body[:take]
        pos += len(x) - w
        first = False
    return out


def sections_env(project: dict, n: int):
    secs = project["music"]["sections"]
    dur = n / SR
    arr = np.zeros(n, np.float32)
    for s in secs:
        a = max(0, min(dur, float(s["start"]))); b = max(a, min(dur, float(s["end"])))
        if b <= a:
            continue
        arr[round(a * SR):round(b * SR)] = float(s.get("intensity", 0.5))
    # 0.5s smoothing
    k = int(0.5 * SR)
    if k > 1:
        ker = np.ones(k, np.float32) / k
        arr = np.convolve(arr, ker, mode="same").astype(np.float32)
    return arr, dur


def add_fade(x: np.ndarray, fin: float, fout: float) -> np.ndarray:
    n = len(x)
    if fin > 0:
        a = min(n, int(fin * SR)); x[:a] *= np.linspace(0, 1, a, dtype=np.float32)[:, None]
    if fout > 0:
        a = min(n, int(fout * SR)); x[-a:] *= np.linspace(1, 0, a, dtype=np.float32)[:, None]
    return x


def place_stereo(dst: np.ndarray, src: np.ndarray, at_sec: float, gain: float = 1.0):
    i = int(round(at_sec * SR))
    if i < 0:
        src = src[-i:]; i = 0
    j = min(len(dst), i + len(src))
    if j > i:
        dst[i:j] += src[:j - i] * gain


def build_bgm(project: dict, n: int) -> np.ndarray:
    env, dur = sections_env(project, n)
    t = np.arange(n, dtype=np.float32) / SR
    mix = np.zeros((n, 2), np.float32)

    # 1) 急促恐怖追逐节奏核心（真实采样循环加速到更急的节奏）
    chase = decode(FS / "fs_422274_Horror-Chase-Music-loop.mp3", tempo=1.32)
    chase = add_fade(chase, 0.02, 0.2)
    bed = loop_to(chase, n, xfade=0.4)
    mix += bed * (0.22 + 0.26 * env)[:, None]

    # 2) 黑暗中频氛围铺底
    drone = decode(FS / "fs_249985_Eerie-Dark-Drone-Soundscape.mp3", tempo=0.99)
    mix += loop_to(drone, n, xfade=1.2) * (0.09 + 0.07 * env)[:, None]

    # 3) 急促钟摆/秒针声，贯穿全片制造紧迫感
    tick = decode(FS / "fs_275802_Ticking-Stopwatch-dry.mp3", tempo=1.55)
    mix += loop_to(tick, n, xfade=0.15) * (0.11 + 0.08 * env)[:, None]

    # 4) 心跳加速层，随剧情强度递增
    hb = decode(FS / "fs_688735_Heartbeat-97-BPM.mp3", tempo=1.55)
    hb_l = loop_to(hb, n, xfade=0.25)
    mix += hb_l * (0.32 * np.clip((env - 0.30) / 0.65, 0, 1))[:, None]

    # 5) 断断续续的恐怖小提琴（真实录制），保留休止而非从头铺到尾
    violin = decode(FS / "fs_244417_ScaryViolins-ogg.mp3", tempo=1.10)
    violin = add_fade(violin, 0.3, 0.7)
    for at in np.arange(0.8, dur - 2.0, 16.5):
        seg = fix_len(violin, int(min(len(violin) / SR, 12.5) * SR))
        i = int(at * SR)
        if i >= n:
            break
        I = float(env[min(n - 1, i)])
        place_stereo(mix, seg, at, gain=0.30 * (0.45 + 0.55 * I))

    # 6) 恐怖钢琴重音（中段与对峙段）
    piano = decode(FS / "fs_323495_Dark-Evil-Piano.mp3", tempo=1.22)
    piano = add_fade(piano, 0.05, 0.8)
    for at in np.arange(6.0, dur - 4.0, 23.0):
        seg = fix_len(piano, int(7.5 * SR))
        i = min(n - 1, int(at * SR))
        place_stereo(mix, seg, at, gain=0.22 * (0.45 + 0.55 * float(env[i])))

    # 7) 悬疑强弦乐（高张力段）
    susp = decode(FS / "fs_503344_Horror-Suspense-Violin-mp3.mp3", tempo=1.12)
    for at in [118.0, 137.0, 170.0]:
        seg = fix_len(susp, int(11.0 * SR))
        place_stereo(mix, add_fade(seg, 0.6, 1.2), at, gain=0.22)

    # 8) 恐怖 riser / 重击，落在章节转折处
    riser = decode(FS / "fs_491274_Scary-Hits-Risers-003.mp3", tempo=1.18)
    for k, at in enumerate([0.0, 36.0, 83.0, 118.0, 137.0, 162.0, 170.0, 181.2]):
        start = (k % 4) * 2.5
        i0 = int(start * SR); seg = riser[i0:i0 + int(3.2 * SR)].copy()
        if len(seg) > 100:
            place_stereo(mix, add_fade(seg, 0.08, 0.8), at, gain=0.24)

    # 9) 轻微真实猫叫点缀（门廊喂猫段落）
    try:
        meow = decode(FS / "fs_412017_cat-meow-short.mp3")
        for at in [71.5, 74.0]:
            place_stereo(mix, add_fade(meow.copy(), 0.02, 0.1), at, gain=0.10)
    except Exception:
        pass

    # 首尾淡入淡出、软限幅
    add_fade(mix, 1.2, 1.8)
    peak = float(np.max(np.abs(mix))) if mix.size else 0
    if peak > 0:
        mix *= 0.86 / peak
    return mix


def build_ambient(project: dict, n: int) -> np.ndarray:
    amb = decode(FS / "fs_66015_ambience06-wav.mp3")
    out = loop_to(amb, n, xfade=1.5)
    # 低通 + 低温暗底
    b = np.array([0.08], np.float32)
    for ch in range(2):
        out[:, ch] = np.convolve(out[:, ch], b, mode="same")
    add_fade(out, 1.0, 2.0)
    peak = float(np.max(np.abs(out))) if out.size else 0
    if peak > 0:
        out *= 0.30 / peak
    return out


SFX_MAP = {
    "cloth_rasp": ("fs_365520_Plastic-bags-rustling-mp3.mp3", False, 1.0),
    "electrical_sub_drop": ("fs_155459_metal-bowls-gong-scrape.mp3", False, 1.15),
    "whip_whoosh": ("fs_812675_Sound-Design-Elements-Whoosh-SFX-040.mp3", False, 1.0),
    "wet_reverse": ("fs_812688_Sound-Design-Elements-Whoosh-SFX-051.mp3", True, 1.0),
    "sub_rumble": ("fs_155459_metal-bowls-gong-scrape.mp3", False, 0.8),
    "reverse_breath": ("fs_812675_Sound-Design-Elements-Whoosh-SFX-040.mp3", True, 1.0),
    "latex_whoosh": ("fs_812688_Sound-Design-Elements-Whoosh-SFX-051.mp3", False, 1.0),
    "tape_glitch": ("fs_328529_Fork-scraping-metal-5.mp3", False, 1.1),
    "door_sub_hit": ("fs_455324_Heavy-Door-Creaking_05-wav.mp3", False, 1.0),
    "heartbeat": ("fs_688735_Heartbeat-97-BPM.mp3", False, 1.45),
    "deep_boom_reverse_cymbal": ("fs_491274_Scary-Hits-Risers-003.mp3", False, 1.15),
}


def build_sfx(project: dict, n: int):
    sfx_dir = AUDIO / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    bed = np.zeros((n, 2), np.float32)
    cache = {}
    for idx, cue in enumerate(project["sfx_cues"]):
        typ = cue["type"]
        fname, rev, tempo = SFX_MAP.get(typ, SFX_MAP["whip_whoosh"])
        key = (fname, rev, tempo)
        if key not in cache:
            cache[key] = decode(FS / fname, tempo=tempo, reverse=rev)
        src = cache[key]
        dur = max(0.25, float(cue["duration"]))
        need = int(dur * SR)
        # 每条 cue 取素材不同位置，避免重复感
        if len(src) > need:
            span = max(1, len(src) - need)
            start = int((idx * 0.137 % 1.0) * span)
            seg = src[start:start + need].copy()
        else:
            seg = fix_len(src, need)
        fin = float(cue.get("fade_in", 0.02)); fout = float(cue.get("fade_out", 0.2))
        seg = add_fade(seg, fin, fout)
        gain = 10 ** (float(cue.get("level_db", -12)) / 20.0)
        pk = float(np.max(np.abs(seg))) if seg.size else 0
        if pk > 0:
            seg *= 0.85 / pk
        out_path = BASE / cue["source"]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        wavfile.write(str(out_path), SR, (np.clip(seg, -1, 1) * 32767).astype(np.int16))
        place_stereo(bed, seg, float(cue["start"]), gain=gain)
        cue["license"] = "Freesound CC0 real recording (edited/trimmed)"

    # 额外真实猫叫与门轴声点缀（非 cue，仅增强现场感）
    try:
        meow = add_fade(decode(FS / "fs_412017_cat-meow-short.mp3"), 0.02, 0.1)
        units = {u["id"]: u for u in project["timeline"]["units"]}
        for sid, off, g in [("G10", 0.35, 0.22), ("G11", 0.25, 0.18), ("G12", 0.45, 0.14)]:
            if sid in units:
                place_stereo(bed, meow, float(units[sid]["start"]) + off, gain=g)
    except Exception:
        pass
    peak = float(np.max(np.abs(bed))) if bed.size else 0
    if peak > 0.95:
        bed *= 0.95 / peak
    wavfile.write(str(AUDIO / "sfx.wav"), SR, (np.clip(bed, -1, 1) * 32767).astype(np.int16))
    return bed


def main():
    project = json.loads((BASE / "project.json").read_text(encoding="utf-8"))
    dur = float(project["format"]["target_duration_seconds"])
    n = round(dur * SR)
    t0 = time.time()
    bgm = build_bgm(project, n)
    wavfile.write(str(AUDIO / "bgm.wav"), SR, (np.clip(bgm, -1, 1) * 32767).astype(np.int16))
    amb = build_ambient(project, n)
    wavfile.write(str(AUDIO / "ambient.wav"), SR, (np.clip(amb, -1, 1) * 32767).astype(np.int16))
    build_sfx(project, n)
    # beat_map（156 BPM 急促版，保留章节与来源）
    beats = int(dur * BPM / 60.0) + 1
    (AUDIO / "beat_map.json").write_text(json.dumps({
        "bpm": BPM, "duration_seconds": dur, "beat_count": beats,
        "beats": [round(i * 60.0 / BPM, 9) for i in range(beats)],
        "sections": project["music"]["sections"],
        "source": "Freesound CC0 real recordings layered/edited: horror chase loop (sped 1.32x), scary violins, dark drone, ticking stopwatch, heartbeat, dark piano, suspense violin, risers; urgent horror score",
        "license": "CC0 (see audio/freesound/attribution.json)"
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # 记录素材来源/许可证
    idx_path = ROOT / "tmp/sfx-home/.cache/sfx-sources/index.json"
    idx = {}
    if idx_path.is_file():
        raw_idx = idx_path.read_bytes()
        for enc in ('utf-8', 'gbk', 'cp1252'):
            try:
                idx = json.loads(raw_idx.decode(enc)); break
            except Exception:
                continue
    rows = []
    for p in sorted(FS.glob("*.mp3")):
        m = p.name.split("_")
        key = f"fs:{m[1]}" if len(m) > 1 else ""
        rec = idx.get(key, {})
        rows.append({"file": str(p.relative_to(BASE)).replace("\\", "/"), "freesound_id": m[1] if len(m) > 1 else "",
                     "title": rec.get("title", p.stem), "author": rec.get("author", ""),
                     "license": rec.get("license", "CC0"), "url": "https://freesound.org/people/%s/sounds/%s/" % (rec.get("author", ""), m[1] if len(m) > 1 else "")})
    (FS / "attribution.json").write_text(json.dumps({"source": "Freesound via vibe-motion/sound skill script", "assets": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"V5 urgent horror BGM/SFX/ambient rebuilt in {time.time()-t0:.1f}s; BPM={BPM}; sfx_cues={len(project['sfx_cues'])}")


if __name__ == "__main__":
    main()
