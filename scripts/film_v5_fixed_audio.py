#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V5 修订版配乐：以真实 Freesound 悲凉小提琴/大提琴/钢琴多段落编排替代重复的“噔噔噔”节拍，
降低整体音量；SFX 保持真实素材并适配剪除后的新时间线。"""
from __future__ import annotations
import json, subprocess, math
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/film-projects/white-gloves-v5"
DST = ROOT / "data/film-projects/white-gloves-v5-fixed"
FS = DST / "audio/freesound"
FFMPEG = str((ROOT / "tools/ffmpeg/bin/ffmpeg.exe").resolve())
SR = 48000
BPM = 180.0


def decode_fx(path, af):
    cmd = [FFMPEG, "-v", "error", "-i", str(path), "-af", af, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def _norm_peak(x, peak=1.0):
    p = float(np.max(np.abs(x))) if x.size else 0.0
    return x * (peak / p) if p > 0 else x


def build_trophy_thud():
    """奖杯砸落闷响“咚”（加长加沉版，3.0s）：
    真实 Low-impact 长尾低频 + 低通 DullThud 主体 + 低通 Boom 次低频，整体再做 520Hz 低通与慢衰减，
    声音更沉闷、尾音更长、瞬态更不尖。"""
    low = decode_fx(FS / "fs_430978_Low-impact-wav.mp3",
                    "atrim=start=0.78:end=4.30,asetpts=PTS-STARTPTS,lowpass=f=150,volume=1.0")
    td = decode_fx(FS / "fs_653370_DullThud-wav.mp3", "lowpass=f=520,volume=1.0")
    boom = decode_fx(FS / "fs_523783_Boom-Explosion.mp3",
                     "atrim=start=0:end=2.60,asetpts=PTS-STARTPTS,lowpass=f=90,volume=1.0")
    n = int(3.0 * SR)
    out = np.zeros((n, 2), np.float32)
    for x, g in [(low, 0.95), (td, 0.85), (boom, 0.90)]:
        x = _norm_peak(x, 1.0)
        L = min(len(x), n)
        out[:L] += x[:L] * g
    # 整体再低通，去掉尖锐高频，使“咚”更闷
    sos = signal.butter(2, 520, btype="lowpass", fs=SR, output="sos")
    out = signal.sosfilt(sos, out, axis=0).astype(np.float32)
    att = int(0.008 * SR)
    if att > 1:
        out[:att] *= np.linspace(0, 1, att, dtype=np.float32)[:, None]
    fo = int(1.35 * SR)
    out[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None] ** 1.35
    peak = float(np.max(np.abs(out))) if out.size else 0
    if peak: out *= 0.95 / peak
    return out


def decode(path, tempo=1.0, reverse=False):
    cmd = [FFMPEG, "-v", "error", "-i", str(path)]
    af = []
    if tempo != 1.0: af.append(f"atempo={tempo:.4f}")
    if reverse: af.append("areverse")
    if af: cmd += ["-af", ",".join(af)]
    cmd += ["-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def fix_len(x, n):
    if len(x) >= n: return x[:n].copy()
    y = np.zeros((n, 2), np.float32); y[:len(x)] = x; return y


def add_fade(x, fin, fout):
    n = len(x)
    if fin > 0:
        a = min(n, int(fin * SR)); x[:a] *= np.linspace(0, 1, a, dtype=np.float32)[:, None]
    if fout > 0:
        a = min(n, int(fout * SR)); x[-a:] *= np.linspace(1, 0, a, dtype=np.float32)[:, None]
    return x


def place(dst, src, at, gain=1.0, fin=0.0, fout=0.0, pan=0.0):
    src = add_fade(src.copy(), fin, fout)
    i = int(round(at * SR)); j = min(len(dst), i + len(src))
    if j <= i: return
    seg = src[:j - i] * gain
    dst[i:j, 0] += seg[:, 0] * math.sqrt((1 - pan) * .5) * 1.4142
    dst[i:j, 1] += seg[:, 1] * math.sqrt((1 + pan) * .5) * 1.4142


def sections_env(project, n):
    dur = n / SR; arr = np.zeros(n, np.float32)
    for s in project['music']['sections']:
        a = max(0, min(dur, float(s['start']))); b = max(a, min(dur, float(s['end'])))
        if b > a: arr[round(a * SR):round(b * SR)] = float(s.get('intensity', .5))
    k = int(0.8 * SR)
    if k > 1: arr = np.convolve(arr, np.ones(k, np.float32) / k, mode='same').astype(np.float32)
    return arr, dur


def build_bgm(project, n):
    env, dur = sections_env(project, n)
    mix = np.zeros((n, 2), np.float32)
    cache = {}

    def get(name, tempo=1.0):
        key = (name, tempo)
        if key not in cache: cache[key] = decode(FS / name, tempo=tempo)
        return cache[key]

    # 1) 连续但自然变化的悲凉弦乐床（长录音，非短 loop）
    bed = get('fs_414442_Sweeping-Sad-Strings-wav.mp3')
    bed = fix_len(bed[:n], n)
    bed = add_fade(bed, 2.0, 3.0)
    env_norm = 0.35 + 0.45 * np.clip(env, 0, 1)
    mix += bed * (0.24 * env_norm)[:, None]

    # 2) 多段不同来源的悲凉独奏小提琴/小提琴+弦乐/钢琴交替，不重复同一旋律
    phrases = [
        (0.4, 'fs_518568_Violin-Solo-Little-Sad-Story-Mastering.mp3', 0.0, 11.1, 0.55, -0.12),
        (12.6, 'fs_577070_Sad-Violin.mp3', 0.0, 15.6, 0.52, 0.10),
        (28.8, 'fs_394288_Sad-Violin-and-Orchestra-wav.mp3', 0.0, 16.4, 0.48, 0.0),
        (45.0, 'fs_839571_Contemplative-String-Loop-Violin-and-Cel.mp3', 3.0, 18.0, 0.42, -0.08),
        (61.0, 'fs_759033_Type-3-Sad-Violine-Piano-Music-Low.mp3', 4.0, 18.0, 0.42, 0.08),
        (76.5, 'fs_547076_Melancholy-violin-piano.mp3', 12.0, 18.0, 0.46, 0.0),
        (92.0, 'fs_377258_Sad-Violin-wav.mp3', 30.0, 17.0, 0.46, 0.10),
        (108.5, 'fs_372072_Sad-Huqin-wav-95bpm.mp3', 0.0, 15.5, 0.33, -0.10),
        (122.5, 'fs_518568_Violin-Solo-Little-Sad-Story-Mastering.mp3', 0.0, 11.1, 0.46, 0.05),
    ]
    for at, fn, off, length, gain, pan in phrases:
        x = get(fn)
        i0 = int(off * SR); x = x[i0:i0 + int(length * SR)]
        place(mix, x, at, gain=gain * (0.75 + 0.35 * float(env[min(n - 1, int(at * SR))])), fin=1.2, fout=1.4, pan=pan)

    # 3) 低音量暗色弦乐 drone 作底，随场景强度呼吸（不再是高频节拍）
    drone = get('fs_249985_Eerie-Dark-Drone-Soundscape.mp3')
    for at in np.arange(0.0, dur, len(drone) / SR - 0.5):
        place(mix, drone, at, gain=0.10 + 0.05 * env[min(n - 1, int(at * SR))], fin=1.5, fout=1.8)

    add_fade(mix, 2.0, 2.5)
    # 明显降低 BGM 峰值（相对对白更轻），不再盖过人声
    peak = float(np.max(np.abs(mix))) if mix.size else 0
    if peak > 0:
        mix *= 0.36 / peak
    return mix


def build_ambient(project, n):
    amb = decode(FS / "fs_66015_ambience06-wav.mp3")
    out = np.zeros((n, 2), np.float32)
    xf = int(1.5 * SR)
    pos = 0
    while pos < n:
        seg = amb[:n - pos]
        place(out, seg, pos / SR, gain=1.0, fin=1.0 if pos == 0 else 1.0, fout=2.0 if pos + len(seg) >= n else 1.0)
        pos += max(1, len(amb) - xf)
    add_fade(out, 1.5, 2.0)
    peak = float(np.max(np.abs(out))) if out.size else 0
    if peak: out *= 0.22 / peak
    return out


def build_sfx(project, n):
    # 真实素材：桥段 whoosh（来自 Freesound 原始 whoosh） + 文字 hit 复用 V5 真实素材
    bed = np.zeros((n, 2), np.float32)
    # 转场点由 edit_meta 的新时间线片段起点推导（含 32 帧慢转场）
    meta = json.loads((DST / "tmp/edit_meta.json").read_text(encoding="utf-8"))
    lens = meta["raw_segment_frames"]
    tfs = meta.get("transition_frames_list") or [int(meta["transition_frames"])] * (len(lens) - 1)
    starts_frames = []; cur = 0
    for i, ln in enumerate(lens):
        if i > 0: cur += lens[i - 1] - int(tfs[i - 1])
        starts_frames.append(cur)
    joins = [s / 24.0 for s in starts_frames[1:]]
    wh1 = decode(FS / "fs_812675_Sound-Design-Elements-Whoosh-SFX-040.mp3")
    wh2 = decode(FS / "fs_812688_Sound-Design-Elements-Whoosh-SFX-051.mp3")
    for k, t in enumerate(joins):
        src = wh1 if k % 2 == 0 else wh2
        place(bed, fix_len(src, int(0.65 * SR)), max(0, t - 0.22), gain=0.55, fin=0.03, fout=0.35, pan=0.0)
    # 1:56 奖杯砸落闷响“咚”：延后到 116.68s（奖杯挥落后），3.0s 沉闷长尾
    thud = build_trophy_thud()
    place(bed, thud, 116.68, gain=1.0, fin=0.004, fout=1.20, pan=0.0)
    # 猫叫真实素材，放在猫相关镜头
    meow = decode(FS / "fs_412017_cat-meow-short.mp3")
    for t, g in [(48.4, 0.18), (52.1, 0.14), (56.0, 0.12)]:
        place(bed, fix_len(meow, int(1.5 * SR)), t, gain=g, fin=0.02, fout=0.15)
    # 文字动效的轻微脉冲：复用 V5 真实素材生成的低频 hit，音量压低
    for c in project.get('text_cues', []):
        if c.get('kind') not in ('monologue', 'recording', 'title'): continue
        old_id = c['id']
        cand = SRC / 'audio/sfx' / f'{old_id}_hit.wav'
        if not cand.exists():
            # 新加的林默独白复用同类型 hit
            cand = SRC / 'audio/sfx/v4mono11_hit.wav'
        if cand.exists():
            hit = decode(cand)
            length = min(len(hit), int(1.0 * SR))
            place(bed, hit[:length], float(c['start']), gain=(0.24 if c.get('kind') == 'title' else 0.10),
                  fin=0.01, fout=min(0.5, length / SR * .6))
    peak = float(np.max(np.abs(bed))) if bed.size else 0
    if peak > 0.9: bed *= 0.9 / peak
    return bed


def main():
    project = json.loads((DST / 'project.json').read_text(encoding='utf-8'))
    dur = float(project['format']['target_duration_seconds'])
    n = round(dur * SR)
    bgm = build_bgm(project, n)
    wavfile.write(str(DST / 'audio/bgm.wav'), SR, (np.clip(bgm, -1, 1) * 32767).astype(np.int16))
    amb = build_ambient(project, n)
    wavfile.write(str(DST / 'audio/ambient.wav'), SR, (np.clip(amb, -1, 1) * 32767).astype(np.int16))
    sfx = build_sfx(project, n)
    wavfile.write(str(DST / 'audio/sfx.wav'), SR, (np.clip(sfx, -1, 1) * 32767).astype(np.int16))
    thud_clip = build_trophy_thud()
    wavfile.write(str(DST / 'audio/trophy_thud.wav'), SR, (np.clip(thud_clip, -1, 1) * 32767).astype(np.int16))
    beats = int(dur * BPM / 60.0) + 1
    (DST / 'audio/beat_map.json').write_text(json.dumps({
        'bpm': BPM, 'duration_seconds': dur, 'beat_count': beats,
        'beats': [round(i * 60.0 / BPM, 9) for i in range(beats)],
        'sections': project['music']['sections'],
        'source': 'Freesound CC0 real recordings: varied sorrowful solo violin / violin+orchestra / contemplative strings / sad violin-piano / huqin / dark drone; lowered BGM level; no repetitive chase/ticking motif; trophy dull thud at 116.68s, 3.0s low-passed Low-impact + DullThud + Boom'
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    # attribution
    idx_path = ROOT / 'tmp/sfx-home/.cache/sfx-sources/index.json'
    idx = {}
    if idx_path.is_file():
        raw = idx_path.read_bytes()
        for enc in ('utf-8', 'gbk', 'cp1252'):
            try: idx = json.loads(raw.decode(enc)); break
            except Exception: continue
    rows = []
    for p in sorted(FS.glob('*.mp3')):
        parts = p.name.split('_'); fid = parts[1] if len(parts) > 1 else ''
        rec = idx.get(f'fs:{fid}', {})
        rows.append({'file': str(p.relative_to(DST)).replace('\\', '/'), 'freesound_id': fid,
                     'title': rec.get('title', p.stem), 'author': rec.get('author', ''),
                     'license': rec.get('license', 'CC0'),
                     'url': f"https://freesound.org/people/{rec.get('author','')}/sounds/{fid}/"})
    (FS / 'attribution.json').write_text(json.dumps({'source': 'Freesound via vibe-motion/sound skill', 'assets': rows}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('fixed BGM/SFX/ambient built', dur, 'peak bgm', float(np.max(np.abs(bgm))))


if __name__ == '__main__':
    main()
