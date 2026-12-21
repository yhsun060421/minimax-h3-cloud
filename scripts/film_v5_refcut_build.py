#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在 V5 最终修订版基础上：
1) 把参考视频中与 V5 画面/剧情一致的旁白以林默同一豆包3.0声线加入，并生成参考风格中英双语字幕；
2) 用参考视频“即将上映”“白手套”两个镜头替换 V5 原“白手套”片尾，主体 BGM 在“即将上映”处戛然而止，
   片尾直接使用参考 MP4 对应音频。
旧 V5 最终修订版不覆盖；输出独立项目 data/film-projects/white-gloves-v5-refcut/。
"""
from __future__ import annotations
import json, math, subprocess, shutil
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy import signal
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "data/film-projects/white-gloves-v5-fixed"
DST = ROOT / "data/film-projects/white-gloves-v5-refcut"
REF = ROOT / "tmp/ref_video/reference.mp4"
FFMPEG = str((ROOT / "tools/ffmpeg/bin/ffmpeg.exe").resolve())
FFPROBE = str((ROOT / "tools/ffmpeg/bin/ffprobe.exe").resolve())
SR = 48000
FPS = 24
CUT_FRAME = 3112                 # 129.666667s：旧“白手套”片名镜头起点
CUT_SEC = CUT_FRAME / FPS
COMING_FRAMES = 42               # “即将上映” 1.750s
TITLE_FRAMES = 82                # “白手套” 3.416667s
END_FRAMES = COMING_FRAMES + TITLE_FRAMES
TOTAL_FRAMES = CUT_FRAME + END_FRAMES  # 3236
TOTAL_SEC = TOTAL_FRAMES / FPS         # 134.833333s
TARGET_VOICE_RMS = 0.094  # 与现有林默在 loudnorm 后最终混音中的音量对齐（约 2.6x）

FONT_CN = "C:/Windows/Fonts/NotoSerifSC-VF.ttf"
FONT_EN = "C:/Windows/Fonts/timesi.ttf"

# 16 段旁白音频（19 条字幕；N05g 拆 3 条、N08g 拆 2 条）
NARR = [
    # id, raw filename, start, atempo, zh, en, emphasis_note
    ("N01", "N01b.wav", 4.50, 1.0, "都说，完美的犯罪不存在", "It is said that there is no such thing as a perfect crime"),
    ("N02", "N02.wav", 17.62, 1.0, "我从事物证技术相关的工作", "I work in evidence technology."),
    ("N03", "N03.wav", 20.45, 1.0, "长期和痕迹证据打交道", "Dealing with trace evidence for a long time"),
    ("N04", "N04.wav", 23.25, 1.0, "已经习惯保持谨慎", "Used to be cautious"),
    ("N05g", "N05g.wav", 29.30, 1.29, None, None),  # 拆 3 条字幕
    ("N08g", "N08g.wav", 42.08, 1.26, None, None),  # 拆 2 条字幕
    ("N10", "N10.wav", 52.00, 1.0, "好不乖的猫", "Nice cat"),
    ("N11", "N11.wav", 65.25, 1.0, "时间不多了", "Time is running out"),
    ("N12", "N12.wav", 66.40, 1.0, "每一处破绽", "Every flaw"),
    ("N13", "N13.wav", 67.68, 1.0, "都可能要了命", "Could kill"),
    ("N14", "N14.wav", 74.80, 1.0, "她是个好人", "She was a good person."),
    ("N15", "N15.wav", 76.78, 1.0, "也是个蠢人", "Also a fool"),
    ("N16", "N16.wav", 78.18, 1.0, "她到死都不敢相信", "She couldn't believe it until she died"),
    ("N17", "N17.wav", 80.02, 1.0, "推开这扇门的", "Pushed open this door"),
    ("N18", "N18.wav", 81.36, 1.0, "会是她最信任的人", "Will be the person she trusts the most"),
    ("N19", "N19b.wav", 123.05, 1.0, "什么都没留下", "Nothing was left behind"),
]
SPLITS = {
    "N05g": [
        ("N05", "生活中碰到老奶奶行动不便", "In life, I encounter a grandmother with limited mobility", 12),
        ("N06", "拎着重物上楼", "Carrying heavy objects upstairs", 7),
        ("N07", "我会上前帮忙", "I will step forward to help", 7),
    ],
    "N08g": [
        ("N08", "房间里放着许多奖杯", "There are many trophies in the room", 10),
        ("N09", "她生前一定也有很多光荣时刻吧", "She must have had many glorious moments", 14),
    ],
}
EXISTING_END = {
    "N01": 4.463, "N02": 17.532, "N03": None, "N04": None,
    "N05g": 29.262, "N08g": None, "N10": None, "N11": 65.131,
    "N12": None, "N13": None, "N14": 74.680, "N15": None, "N16": None,
    "N17": None, "N18": None, "N19": 122.724,
}
# 下一既有字幕起点（避免重叠）
EXISTING_NEXT = {
    "N01": 7.500, "N02": None, "N03": None, "N04": None,
    "N05g": 33.533, "N08g": None, "N10": None, "N11": None,
    "N12": None, "N13": 70.067, "N14": None, "N15": None, "N16": None,
    "N17": None, "N18": 85.967, "N19": 125.817,
}


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd))[:800] + "\n" + (r.stderr or r.stdout)[-1500:])
    return r


def load_narration(raw_name: str, atempo: float):
    raw = DST / "audio/narration_raw" / raw_name
    src = raw
    if abs(atempo - 1.0) > 1e-6:
        tmp = DST / "tmp" / ("tempo_" + raw_name)
        run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw), "-af", f"atempo={atempo:.4f}",
             "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(tmp)])
        src = tmp
    sr, x = wavfile.read(str(src))
    assert sr == SR, sr
    x = x.astype(np.float32) / 32768.0
    if x.ndim == 1:
        x = np.column_stack([x, x])
    # 70Hz 高通，与 V5 对白处理一致
    sos = signal.butter(2, 70, btype="highpass", fs=SR, output="sos")
    x = signal.sosfilt(sos, x, axis=0).astype(np.float32)
    mono = np.abs(x).mean(axis=1)
    win = int(0.01 * SR)
    n = len(mono) // win
    env = np.sqrt((mono[:n * win].reshape(n, win) ** 2).mean(axis=1))
    idx = np.where(env > 0.008)[0]
    if len(idx) == 0:
        raise RuntimeError(f"silent narration {raw_name}")
    a = max(0, idx[0] * win - int(0.035 * SR))
    b = min(len(x), (idx[-1] + 1) * win + int(0.12 * SR))
    y = x[a:b].copy()
    # 边缘淡化
    fi = min(len(y), int(0.012 * SR)); fo = min(len(y), int(0.04 * SR))
    if fi > 1: y[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)[:, None]
    if fo > 1: y[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
    # 按语音段 RMS 对齐现有林默人声
    active = np.abs(y).mean(axis=1) > 0.008
    rms = float(np.sqrt((y[active] ** 2).mean())) if active.any() else 0.0
    if rms > 0:
        y *= TARGET_VOICE_RMS / rms
    pk = float(np.max(np.abs(y))) if len(y) else 0
    if pk > 0.88:
        y *= 0.88 / pk
    return y


def dbg_trim_place():
    pass


def build_audio():
    DST.joinpath("audio").mkdir(parents=True, exist_ok=True)
    DST.joinpath("tmp").mkdir(parents=True, exist_ok=True)
    # 主混音前缀（旧 V5 最终修订版的 mix.wav 0..129.667s）
    sr, mix = wavfile.read(str(FIX / "audio/mix.wav"))
    assert sr == SR
    mix = mix.astype(np.float32) / 32768.0
    n_pref = round(CUT_SEC * SR)
    prefix = mix[:n_pref].copy()
    narr = np.zeros_like(prefix)
    cues = []
    report = []
    # 先计算每段
    placed = []
    for nid, raw_name, start, atempo, zh, en in NARR:
        y = load_narration(raw_name, atempo)
        dur = len(y) / SR
        i0 = round(start * SR)
        i1 = i0 + len(y)
        if i1 > len(narr):
            raise RuntimeError(f"{nid} exceeds prefix")
        narr[i0:i1] += y
        item = dict(id=nid, raw=raw_name, start=round(start, 3), end=round(start + dur, 3),
                    dur=round(dur, 3), atempo=atempo)
        placed.append(item)
        report.append(item)
        if nid in SPLITS:
            parts = SPLITS[nid]; total_chars = sum(p[3] for p in parts); cur = start
            for k, (sub_id, szh, sen, chars) in enumerate(parts):
                seg_dur = dur * chars / total_chars
                c_end = cur + seg_dur if k + 1 < len(parts) else start + dur
                cues.append(dict(id=sub_id, zh=szh, en=sen, start=round(cur, 3), end=round(c_end, 3)))
                cur = c_end
        else:
            cues.append(dict(id=nid, zh=zh, en=en, start=round(start, 3), end=round(start + dur, 3)))
    # 字幕显示延长一点但不相撞（先统一提前起点，再按相邻起点裁尾）
    for c in cues:
        c["_audio_end"] = c["end"]
        c["start"] = round(max(0.0, c["start"] - 0.03), 3)
    cues.sort(key=lambda c: c["start"])
    for i, c in enumerate(cues):
        nxt = cues[i + 1]["start"] if i + 1 < len(cues) else None
        end = c["_audio_end"] + 0.12
        base_id = c["id"]
        next_existing = EXISTING_NEXT.get(base_id)
        for nid in ("N05g", "N08g"):
            if nid in SPLITS and base_id in [p[0] for p in SPLITS[nid]] and next_existing is None:
                next_existing = EXISTING_NEXT.get(nid)
        if next_existing is not None:
            end = min(end, next_existing - 0.03)
        if nxt is not None:
            end = min(end, nxt - 0.03)
        if end <= c["start"] + 0.2:
            end = c["start"] + 0.2
        c["end"] = round(end, 3)
        c["start_frame"] = int(round(c["start"] * FPS))
        c["end_frame"] = int(round(c["end"] * FPS))
        c.pop("_audio_end", None)
    # 合成并做峰值限幅（新增旁白已按现有林默在最终混音中的电平对齐）
    summ = prefix + narr
    peak = float(np.max(np.abs(summ)))
    rawp = DST / "tmp/prefix_sum_raw.wav"; limp = DST / "tmp/prefix_sum_lim.wav"
    wavfile.write(str(rawp), SR, (np.clip(summ, -1, 1) * 32767).astype(np.int16))
    run([FFMPEG, "-y", "-loglevel", "error", "-i", str(rawp), "-af",
         "alimiter=limit=0.94:attack=5:release=60:level=false",
         "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(limp)])
    sr_l, summ = wavfile.read(str(limp)); summ = summ.astype(np.float32) / 32768.0
    if sr_l != SR: raise RuntimeError("limiter sample rate mismatch")
    # 主体在切点戛然而止：仅 8ms 防爆音收尾
    fo = int(0.008 * SR)
    summ[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
    # 参考 MP4 片尾音频 98.9-104.0667s 直接拿来用
    end_ref = DST / "tmp" / "ending_ref.wav"
    run([FFMPEG, "-y", "-loglevel", "error", "-ss", "98.9", "-t", f"{END_FRAMES/FPS:.6f}", "-i", str(REF),
         "-vn", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(end_ref)])
    sr2, e = wavfile.read(str(end_ref))
    e = e.astype(np.float32) / 32768.0
    n_end = round(END_FRAMES / FPS * SR)
    if len(e) < n_end:
        e = np.vstack([e, np.zeros((n_end - len(e), 2), np.float32)])
    e = e[:n_end]
    final = np.vstack([summ, e])
    n_total = round(TOTAL_SEC * SR)
    if len(final) < n_total:
        final = np.vstack([final, np.zeros((n_total - len(final), 2), np.float32)])
    final = final[:n_total]
    # 整体 -0.3dB，确保真峰值不超过 -1 dBTP（不改变片尾参考音频内容）
    final *= 10 ** (-0.8 / 20.0)
    # 峰值保护
    fp = float(np.max(np.abs(final)))
    if fp > 0.99:
        final *= 0.99 / fp
    wavfile.write(str(DST / "audio/narration_stem.wav"), SR, (np.clip(narr, -1, 1) * 32767).astype(np.int16))
    wavfile.write(str(DST / "audio/final_mix.wav"), SR, (np.clip(final, -1, 1) * 32767).astype(np.int16))
    # 保存字幕与报告
    (DST / "tmp/added_cues.json").write_text(json.dumps(cues, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (DST / "output").mkdir(exist_ok=True)
    (DST / "output/narration_report.json").write_text(json.dumps({
        "voice": "multi_male_xuanyijieshuo_v3_uranus_bigtts (Doubao TTS 3.0, same as V5 林默)",
        "model": "doubao-seed-tts-3.0", "source_reference": str(REF),
        "lines": report, "added_subtitles": cues,
        "cut_seconds": CUT_SEC, "ending_seconds": END_FRAMES / FPS, "total_seconds": TOTAL_SEC,
        "ending_bgm_source": "reference.mp4 98.900-104.0667s direct audio",
        "prefix_peak_before_guard": round(peak, 4), "final_peak": round(fp, 4), "global_gain_db": -0.8, "limiter": "alimiter=limit=0.94:attack=5:release=60:level=false",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("narration clips:", len(placed), "subtitle cues:", len(cues), "final audio", len(final) / SR)
    for c in cues:
        print(f"{c['id']} {c['start']:7.3f}-{c['end']:7.3f}  {c['zh']} / {c['en']}")
    return cues


def render_cue_png(cue):
    W, H = 1280, 720
    # 参考视频 1080p 字幕：中文 NotoSerifSC Medium ~35px(720p)、字距 2px；英文 Times New Roman Italic 21px
    cn_font = ImageFont.truetype(FONT_CN, 35)
    try: cn_font.set_variation_by_name("Medium")
    except Exception: pass
    en_font = ImageFont.truetype(FONT_EN, 21)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("L", (W, H), 0)

    def draw_cn(target, fill, stroke=0):
        d = ImageDraw.Draw(target)
        text = cue["zh"]
        widths = [cn_font.getlength(ch) for ch in text]
        total = sum(widths) + 2.0 * (len(text) - 1)
        x = (W - total) / 2.0
        # 用 bbox 对齐到参考位置：中文 ink top ~644, bottom ~676（720p）
        tmp = Image.new("L", (W, 120), 0); dt = ImageDraw.Draw(tmp); xx = 0.0
        for ch, wch in zip(text, widths):
            dt.text((xx, 0), ch, font=cn_font, fill=255 if stroke == 0 else 255)
            xx += wch + 2.0
        arr = np.asarray(tmp); ys = np.where((arr > 20).any(axis=1))[0]
        top = 644 - int(ys.min()) if len(ys) else 644
        xx = x
        for ch, wch in zip(text, widths):
            d.text((xx, top), ch, font=cn_font, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
            xx += wch + 2.0

    def draw_en(target, fill, stroke=0):
        d = ImageDraw.Draw(target)
        tmp = Image.new("L", (W, 80), 0); dt = ImageDraw.Draw(tmp)
        tw = en_font.getlength(cue["en"])
        dt.text(((W - tw) / 2, 0), cue["en"], font=en_font, fill=255)
        arr = np.asarray(tmp); ys = np.where((arr > 20).any(axis=1))[0]
        top = 685 - int(ys.min()) if len(ys) else 685
        d.text(((W - tw) / 2, top), cue["en"], font=en_font, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))

    # 阴影层（轻微模糊）
    draw_cn(sh, 255)
    draw_en(sh, 255)
    sh = sh.filter(ImageFilter.GaussianBlur(2.2))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(sh.point(lambda v: int(v * 0.72)))
    # 黑色文字阴影先合成，再白色字（参考字幕白色略暖）
    from PIL import ImageChops
    # 构造黑色阴影（alpha 取自 sh）
    black = Image.new("RGBA", (W, H), (0, 0, 0, 0)); black.putalpha(sh.point(lambda v: int(v * 0.72)))
    layer = Image.alpha_composite(layer, ImageChops.offset(black, 0, 2))
    fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_cn(fg, (245, 245, 245, 255))
    draw_en(fg, (245, 245, 245, 255))
    layer = Image.alpha_composite(layer, fg)
    return layer


def build_video(cues):
    DST.joinpath("tmp").mkdir(parents=True, exist_ok=True)
    # 预渲染字幕
    over = {}
    for c in cues:
        over[c["id"]] = (c["start_frame"], c["end_frame"], render_cue_png(c))
    # 解码源前缀帧
    src_final = FIX / "output/white-gloves-v5-fixed.mp4"
    dec1 = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(src_final), "-frames:v", str(CUT_FRAME),
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    dec2 = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(DST / "tmp/ending_coming.mp4"),
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    dec3 = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(DST / "tmp/ending_title.mp4"),
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    W, H = 1280, 720
    fsz = W * H * 3
    outv = DST / "tmp/video_noaudio.mp4"
    enc = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
                            "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
                            "-frames:v", str(TOTAL_FRAMES), "-movflags", "+faststart", str(outv)],
                           stdin=subprocess.PIPE)
    n = 0
    # prefix
    for i in range(CUT_FRAME):
        buf = dec1.stdout.read(fsz)
        if len(buf) != fsz:
            raise RuntimeError(f"prefix frame {i} short read")
        active = [im for (a, b, im) in over.values() if a <= i < b]
        if active:
            im = Image.frombytes("RGB", (W, H), buf).convert("RGBA")
            for ov in active:
                im = Image.alpha_composite(im, ov)
            buf = im.convert("RGB").tobytes()
        enc.stdin.write(buf); n += 1
    dec1.stdout.close(); dec1.wait()
    for dec, count, label in [(dec2, COMING_FRAMES, "coming"), (dec3, TITLE_FRAMES, "title")]:
        for i in range(count):
            buf = dec.stdout.read(fsz)
            if len(buf) != fsz:
                raise RuntimeError(f"{label} frame {i} short read")
            enc.stdin.write(buf); n += 1
        dec.stdout.close(); dec.wait()
    enc.stdin.close()
    rc = enc.wait()
    if rc != 0 or n != TOTAL_FRAMES:
        raise RuntimeError(f"encode failed rc={rc} frames={n}")
    # mux
    out = DST / "output/white-gloves-v5-refcut.mp4"
    run([FFMPEG, "-y", "-loglevel", "error", "-i", str(outv), "-i", str(DST / "audio/final_mix.wav"),
         "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-ac", "2", "-shortest", "-movflags", "+faststart", str(out)])
    print("wrote", out, "frames", n, "duration", n / FPS)
    return out


def prepare_ending_clips():
    outdir = DST / "tmp"
    outdir.mkdir(parents=True, exist_ok=True)
    specs = [("ending_coming.mp4", 98.900, COMING_FRAMES / FPS, COMING_FRAMES),
             ("ending_title.mp4", 100.633333, TITLE_FRAMES / FPS, TITLE_FRAMES)]
    for name, ss, dur, nf in specs:
        p = outdir / name
        run([FFMPEG, "-y", "-loglevel", "error", "-ss", f"{ss:.6f}", "-t", f"{dur:.6f}", "-i", str(REF),
             "-vf", "fps=24,scale=1280:720:flags=lanczos", "-frames:v", str(nf), "-an",
             "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-r", "24", "-pix_fmt", "yuv420p", str(p)])
        r = subprocess.run([FFPROBE, "-v", "error", "-count_frames", "-select_streams", "v:0",
                            "-show_entries", "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(p)],
                           capture_output=True, text=True)
        got = int(r.stdout.strip())
        if got != nf:
            raise RuntimeError(f"{name} frames {got}!={nf}")
        print("ending clip", name, got, "frames")


def main():
    for d in ["audio/narration_raw", "tmp", "output"]:
        (DST / d).mkdir(parents=True, exist_ok=True)
    prepare_ending_clips()
    cues = build_audio()
    out = build_video(cues)
    print("DONE", out, out.stat().st_size)


if __name__ == "__main__":
    main()
