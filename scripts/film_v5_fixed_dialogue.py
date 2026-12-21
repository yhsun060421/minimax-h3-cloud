#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V5 修订版配音：基于火山方舟/豆包语音合成大模型3.0，带情绪指令与Inline Tag（呼吸/叹息/颤抖/哭腔/愤怒），
并按剪除后的新时间线重排对白；新增林默独白替换警察台词。"""
from __future__ import annotations
import argparse
import asyncio
import base64
import json
import subprocess
import uuid
from pathlib import Path

import numpy as np
from scipy.io import wavfile
import websockets

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/film-projects/white-gloves-v5"
DST = ROOT / "data/film-projects/white-gloves-v5-fixed"
VOLC_CFG = ROOT / "config/volcengine/config.json"
FFMPEG = ROOT / "tools/ffmpeg/bin/ffmpeg.exe"
SR, TTS_SR, FPS = 48000, 24000, 24

VOICE_PROFILES = {
    "S1": dict(voice="multi_male_xuanyijieshuo_v3_uranus_bigtts", speed=1.0, pitch=-2,
               instructions=["低沉沙哑的成年男性声线，气息感强，带轻微喘息与压抑的悲伤，悬疑独白，情绪有起伏，不要平铺直叙"],
               label="豆包语音合成3.0 悬疑解说（约30岁低沉男声，带喘息与情绪起伏）"),
    "S2": dict(voice="multi_female_zhixingnv_v3_uranus_bigtts", speed=1.0, pitch=0,
               instructions=["年轻成年女性，真实情绪起伏，紧张、恐惧、颤抖或压抑愤怒，带情绪铺垫，不要平铺直叙；全片同一角色保持同一声线与音色"],
               label="豆包语音合成3.0 知性女声（带情绪起伏，统一声线）"),
    "S4": dict(voice="multi_female_wenrouxiaoya_v3_uranus_bigtts", speed=0.94, pitch=-2,
               instructions=["慈祥、和蔼、亲切的老奶奶，约七十岁，声音明亮温暖、中气足、带笑意，像对自家晚辈说话，吐字清晰，不要低沉发闷、不要含糊"],
               label="豆包语音合成3.0 温柔小雅（慈祥老奶奶，明亮温暖）"),
    "S3": dict(voice="multi_male_yizhipiannan_v3_uranus_bigtts", speed=1.0, pitch=-3,
               instructions=["成年男性，低沉克制，严肃"], label="豆包语音合成3.0 译制片男"),
}

# 情绪/拟声 Inline Tags（双向流式闭集合支持）与表达指令
TTS_TAG_TEXT = {
    "G01-dl1": "[sighs][sad]她把凶手的声音，留下来了。",
    "G02-dl1": "[tired][sad]只要来过，就会留下痕迹。",
    "G04-dl1": "[sad][tired]我的工作，就是把它们找出来。",
    "G06-dl1": "[happy]小林，又麻烦你了。",
    "G07-dl1": "[sad][tired]她总说，做过的事都会留下痕迹。",
    "G12-dl1": "[tired]没事。",
    "G13-dl1": "[sighs][sad]真相，总得有人说出来。",
    "G14-dl1": "[sighs][sad]她到最后，还相信我。",
    "G16-dl1": "[tired][sad]最难找的，是那些被忽略的东西。",
    "G18-dl1": "[pants][sad]我是你丈夫。〔停顿〕[angry][trembling]你敢举报我？",
    "G19-dl1": "[nervous][trembling]你替他们伪造物证，我全录下了。[angry]明早交给警方。",
    "G22-dl1": "[sad][tired]什么该留下，我分得清。",
    "G24new-dl1": "[sad]警察同志，楼上很安静，没有争吵。",
}
EXTRA_INSTRUCTIONS = {
    "G20-dl1": ["声音从压抑惊恐逐渐爆发，带哭腔与喘息，情绪有层次，不要平铺直叙"],
    "G13-dl1": ["先轻轻叹息再开口，压低声音，疲惫而克制，像独自录音留证的独白，情绪有铺垫，不要平铺直叙"],
    "G19-dl1": ["语速急促、气息急，压低声音但情绪紧张急切，带颤抖与压抑愤怒，像赶在被发现前快速说完；最后一句坚定"],
    "G06-dl1": ["慈祥的老奶奶对晚辈说话，声音明亮温暖、亲切带笑，吐字清晰，不要发闷"],
    "G24new-dl1": ["低沉克制、肯定而疲惫的独白，像对警察平静回答，语气自然，保持与全片林默同一低沉声线"],
    "G18-dl1": ["先低沉缓慢带喘息，停顿后转为被揭穿后的愤怒与颤抖"],
}
SPEED_OVERRIDES = {"G13-dl1": 0.95, "G19-dl1": 1.10, "G24new-dl1": 1.15}
TEXT_OVERRIDES = {}


def load_meta():
    m = json.loads((DST / "tmp/edit_meta.json").read_text(encoding="utf-8"))
    segs = m["segments"]; lens = m["raw_segment_frames"]
    tfs = m.get("transition_frames_list") or [int(m["transition_frames"])] * (len(lens) - 1)
    starts = []; cur = 0
    for i, n in enumerate(lens):
        if i > 0:
            cur += lens[i - 1] - int(tfs[i - 1])
        starts.append(cur)
    return m, segs, starts


def mapper(meta):
    m, segs, starts = load_meta()
    def map_t(t):
        for i, (_, a, b, _) in enumerate(segs):
            if a - 1e-6 <= t < b + 1e-6:
                return round((starts[i] + (t - a) * FPS) / FPS, 3)
        raise ValueError(f"time {t} is inside a cut segment")
    return map_t, m["total_seconds"]


def build_events():
    map_t, total_sec = mapper(None)
    orig = json.loads((SRC / "dialogue_events.json").read_text(encoding="utf-8"))
    removed = {"G03-dl1", "G08-dl1", "G17-dl1", "G20-dl1", "G23-dl1", "G24-dl1"}
    out = []
    for e in orig:
        if e["id"] in removed:
            continue
        ne = dict(e)
        ne["start"] = map_t(float(e["start"]))
        ne["shot_start"] = map_t(float(e["shot_start"]))
        ne["shot_end"] = map_t(float(e["shot_end"]))
        if isinstance(e.get("chunk_starts"), list):
            ne["chunk_starts"] = [map_t(float(x)) for x in e["chunk_starts"]]
        if e["id"] in TEXT_OVERRIDES:
            ne["text"] = TEXT_OVERRIDES[e["id"]]
        ne["clean_text"] = ne["text"]
        ne["tts_text"] = TTS_TAG_TEXT.get(e["id"], ne["text"])
        ne["instructions"] = VOICE_PROFILES[e["speaker"]]["instructions"] + EXTRA_INSTRUCTIONS.get(e["id"], [])
        out.append(ne)
    # 删除原 G23 警员镜头；将“警察同志，楼上很安静，没有争吵。”移到 G24 画面上（替代“真的什么都没有”）
    title_start = round(total_sec - 2.0, 3)
    g24_start = map_t(179.0)
    new_e = {
        "id": "G24new-dl1", "shot": "G24", "speaker": "S1", "voice": VOICE_PROFILES["S1"]["voice"],
        "label": "林默独白", "text": "警察同志，楼上很安静，没有争吵。",
        "clean_text": "警察同志，楼上很安静，没有争吵。",
        "tts_text": TTS_TAG_TEXT["G24new-dl1"],
        "start": round(map_t(179.15), 3), "shot_start": g24_start, "shot_end": title_start,
        "phone": False,
        "instructions": VOICE_PROFILES["S1"]["instructions"] + EXTRA_INSTRUCTIONS.get("G24new-dl1", []),
    }
    out.append(new_e)
    out.sort(key=lambda x: x["start"])
    (DST / "dialogue_events.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (DST / "dialogue_events_clean.json").write_text(json.dumps([
        {k: v for k, v in e.items() if k not in ("tts_text", "instructions")} for e in out
    ], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("fixed dialogue events", len(out), "total_sec", total_sec)
    return out, total_sec


def join_text(text):
    text = text.replace("〔停顿〕", "|").replace("……", "，").replace(".....", "，").strip()
    return [x.strip("，, ") for x in text.split("|") if x.strip("，, ")]


def probe(path):
    r = subprocess.run([str(Path(FFMPEG).with_name("ffprobe.exe")), "-v", "error", "-show_entries",
                        "format=duration", "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return float(r.stdout.strip())


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd))[:800] + "\n" + (r.stderr or r.stdout)[-1500:])


async def synth_one(key, text, voice, speed, pitch, instructions, out_pcm, sem):
    url = f"wss://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice}/streaming-input"
    async with sem:
        async with websockets.connect(url, additional_headers={"X-Api-Key": key, "X-Request-Id": str(uuid.uuid4())},
                                      open_timeout=25, close_timeout=10, max_size=32 * 1024 * 1024) as ws:
            init = {"event": "init", "session_id": str(uuid.uuid4()), "model_id": "doubao-seed-tts-3.0",
                    "language_code": "zh", "output_format": {"format": "pcm", "sample_rate": TTS_SR},
                    "voice_settings": {"speed": float(speed), "volume": 1.0, "pitch": int(pitch),
                                       "instructions": list(instructions or [])}}
            await ws.send(json.dumps(init, ensure_ascii=False))
            audio = bytearray()
            while True:
                msg = await asyncio.wait_for(ws.recv(), timeout=60)
                if isinstance(msg, bytes):
                    continue
                ev = json.loads(msg); name = ev.get("event")
                if name == "ready":
                    await ws.send(json.dumps({"event": "text", "content": text}, ensure_ascii=False))
                    await ws.send(json.dumps({"event": "close"}))
                elif name == "audio":
                    audio.extend(base64.b64decode(ev["audio"]))
                elif name == "error":
                    raise RuntimeError(f"豆包TTS错误: {ev.get('error')}")
                elif name == "final" and ev.get("reason") == "TTS_STREAM_FINAL_REASON_CLOSED":
                    break
            if not audio:
                raise RuntimeError("豆包TTS无音频返回")
            out_pcm.write_bytes(bytes(audio))


async def synth_all(events, total_sec, args):
    cfg = json.loads(VOLC_CFG.read_text(encoding="utf-8"))
    key = cfg.get("speechApiKey") or cfg.get("apiKey")
    outdir = DST / "audio/voice"; raw = outdir / "raw"; raw.mkdir(parents=True, exist_ok=True)
    tasks = []
    for e in events:
        chunks = join_text(e.get("tts_text") or e["text"])
        # 注意：tts_text 可能包含标签后跟正文；按停顿切分时保持标签随对应段
        cs = e.get("chunk_starts") if isinstance(e.get("chunk_starts"), list) else None
        for ci, chunk in enumerate(chunks):
            tid = e["id"] + (f"_p{ci+1}" if len(chunks) > 1 else "")
            cstart = float(cs[ci]) if cs and ci < len(cs) else float(e["start"])
            if ci + 1 < len(chunks):
                nxt = float(cs[ci + 1]) if cs and ci + 1 < len(cs) else cstart + 2.5
                max_dur = max(0.7, nxt - cstart - 0.06)
            else:
                max_dur = max(0.7, float(e["shot_end"]) - cstart - 0.06)
            tasks.append(dict(id=tid, event=e["id"], speaker=e["speaker"], text=chunk,
                              voice=VOICE_PROFILES[e["speaker"]]["voice"],
                              speed=SPEED_OVERRIDES.get(e["id"], VOICE_PROFILES[e["speaker"]]["speed"]),
                              pitch=VOICE_PROFILES[e["speaker"]]["pitch"],
                              instructions=e.get("instructions"), start=cstart, max_dur=max_dur,
                              phone=bool(e.get("phone"))))
    sem = asyncio.Semaphore(3)
    async def one(t):
        base = t["id"].replace("/", "_")
        raw_wav = raw / (base + ".wav"); pcm = raw / (base + ".pcm"); tmpw = raw / (base + ".tmp.wav")
        only = set(filter(None, (args.only or "").split(",")))
        if only and t["event"] not in only:
            if not (raw_wav.exists() and raw_wav.stat().st_size > 1000):
                raise RuntimeError(f"缺少既有语音 {raw_wav}")
            t["dur"] = probe(raw_wav); return
        if args.resume and raw_wav.exists() and raw_wav.stat().st_size > 1000:
            t["dur"] = probe(raw_wav); return
        speed = float(t["speed"]); best = None
        for attempt in range(6):
            await synth_one(key, t["text"], t["voice"], speed, t["pitch"], t["instructions"], pcm, sem)
            run([FFMPEG, "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(TTS_SR), "-ac", "1",
                 "-i", str(pcm), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(tmpw)])
            d = probe(tmpw); best = (tmpw, speed, d)
            if d <= t["max_dur"] - 0.03:
                break
            need = max(0.04, 1.0 - t["max_dur"] / d)
            speed = min(2.0, round(speed + max(0.05, need * 1.1), 3))
        tmpw, speed, d = best
        tmpw.replace(raw_wav)
        pcm.unlink(missing_ok=True)
        t["dur"] = d; t["used_speed"] = speed
    await asyncio.gather(*(one(t) for t in tasks))
    # 合成统一底稿
    n = round(total_sec * SR)
    stem = np.zeros((n, 2), np.float32)
    report = []
    for t in tasks:
        raw_wav = raw / (t["id"].replace("/", "_") + ".wav")
        proc = outdir / ("proc_" + raw_wav.name)
        af = ["aresample=48000", "aformat=sample_fmts=fltp:channel_layouts=stereo", "highpass=f=70"]
        if t["phone"]:
            af += ["highpass=f=180", "lowpass=f=6000", "acompressor=threshold=0.08:ratio=2.5:attack=5:release=60"]
        run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw_wav), "-af", ",".join(af),
             "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(proc)])
        rate_hz, data = wavfile.read(str(proc))
        x = data.astype(np.float32) / 32768.0
        if x.ndim == 1: x = np.column_stack([x, x])
        i0 = round(t["start"] * SR); i1 = min(n, i0 + len(x))
        if i1 > i0: stem[i0:i1] += x[:i1 - i0]
        report.append(dict(id=t["id"], event=t["event"], speaker=t["speaker"], voice=t["voice"], text=t["text"],
                           start_seconds=t["start"], duration_seconds=round(len(x) / SR, 3),
                           max_duration_seconds=round(t["max_dur"], 3), used_speed=t.get("used_speed"),
                           phone=t["phone"], raw=str(raw_wav.relative_to(DST)), processed=str(proc.relative_to(DST))))
    peak = float(np.max(np.abs(stem))) if stem.size else 0
    if peak > 0.95: stem *= 0.95 / peak
    out = DST / "audio/dialogue.wav"
    wavfile.write(str(out), SR, (np.clip(stem, -1, 1) * 32767).astype(np.int16))
    (DST / "audio/dialogue_report.json").write_text(json.dumps({
        "method": "火山方舟/豆包语音合成大模型3.0（WebSocket双向流式；带情绪指令 + Inline Tag 呼吸/叹息/颤抖/哭腔/愤怒）；V5修订版统一后期底稿",
        "model": "doubao-seed-tts-3.0",
        "voices": {k: v["label"] + f" [{v['voice']}]" for k, v in VOICE_PROFILES.items()},
        "duration_seconds": total_sec, "sample_rate": SR, "lines": report,
        "note": "第三轮最终修订：S1 林默固定同一低沉悬疑男声；G24 画面改为原 G23 独白“警察同志，楼上很安静，没有争吵。”并删除原 G23 镜头与“真的什么都没有”；S2 妻子同一知性女声（G13 叹息独白、G19 急切急促）；S4 老奶奶温柔小雅3.0慈祥明亮声线；所有保留语音均有字幕。",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", out, "lines", len(report), "duration", total_sec)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--only", default="", help="仅重配指定事件ID（逗号分隔），其余复用已生成语音并重建底稿")
    args = ap.parse_args()
    events, total_sec = build_events()
    asyncio.run(synth_all(events, total_sec, args))


if __name__ == "__main__":
    main()
