#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为《白手套》V5 生成统一后期配音底稿（火山方舟/豆包语音合成大模型 3.0）。

- 凭证只从项目内 gitignore 配置 `config/volcengine/config.json` 的 `speechApiKey` 读取，不打印、不写日志。
- 通过豆包语音 TTS 3.0 双向流式 WebSocket (`wss://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice_id}/streaming-input`)
  合成 PCM，再转 48kHz 立体声 raw wav 进入统一后期混音。
- 声线（3.0 高质量音色，角色固定同一音色）：
  - S1 林默：multi_male_xuanyijieshuo_v3_uranus_bigtts（悬疑解说 3.0，约 30 岁男声，克制悬疑独白；全部旁白与录音统一）
  - S2 妻子：multi_female_zhixingnv_v3_uranus_bigtts（知性女声 3.0）
  - S3 刑警：multi_male_yizhipiannan_v3_uranus_bigtts（译制片男 3.0，略降调区分）
  - S4 老奶奶：multi_female_wenroushunv_v3_uranus_bigtts（温柔淑女 3.0，放慢降调）
- 只写入 data/film-projects/white-gloves-v5/，不触碰 V4 任何文件。
"""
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
BASE = ROOT / "data/film-projects/white-gloves-v5"
VOLC_CFG = ROOT / "config/volcengine/config.json"
FFMPEG = ROOT / "tools/ffmpeg/bin/ffmpeg.exe"
SR = 48000
TTS_SR = 24000

VOICE_PROFILES = {
    "S1": dict(voice="multi_male_xuanyijieshuo_v3_uranus_bigtts", speed=1.0, pitch=0,
               label="豆包语音合成3.0 悬疑解说（约30岁男声，克制悬疑独白）"),
    "S2": dict(voice="multi_female_zhixingnv_v3_uranus_bigtts", speed=1.0, pitch=0,
               label="豆包语音合成3.0 知性女声"),
    "S3": dict(voice="multi_male_yizhipiannan_v3_uranus_bigtts", speed=1.0, pitch=-3,
               label="豆包语音合成3.0 译制片男（略降调区分刑警）"),
    "S4": dict(voice="multi_female_wenroushunv_v3_uranus_bigtts", speed=0.90, pitch=-3,
               label="豆包语音合成3.0 温柔淑女（放慢降调，老奶奶）"),
}


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd)) + "\n" + r.stderr[-2000:])
    return r


def load_tts_key():
    cfg = json.loads(VOLC_CFG.read_text(encoding="utf-8"))
    key = cfg.get("speechApiKey") or cfg.get("apiKey")
    if not key:
        raise RuntimeError("config/volcengine/config.json 缺少 speechApiKey")
    return key


def join_text(text):
    text = text.replace("〔停顿〕", "|").replace("……", "，").replace(".....", "，").strip()
    return [x.strip("，, ") for x in text.split("|") if x.strip("，, ")]


def probe_duration(path):
    r = subprocess.run([str(Path(FFMPEG).with_name("ffprobe.exe")), "-v", "error", "-show_entries",
                        "format=duration", "-of", "default=nw=1:nk=1", str(path)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return float(r.stdout.strip())


async def synth_volc_pcm(key, text, voice, speed, pitch, out_pcm, sem):
    url = f"wss://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice}/streaming-input"
    async with sem:
        async with websockets.connect(url, additional_headers={"X-Api-Key": key, "X-Request-Id": str(uuid.uuid4())},
                                      open_timeout=25, close_timeout=10, max_size=32 * 1024 * 1024) as ws:
            init = {"event": "init", "session_id": str(uuid.uuid4()), "model_id": "doubao-seed-tts-3.0",
                    "language_code": "zh", "output_format": {"format": "pcm", "sample_rate": TTS_SR},
                    "voice_settings": {"speed": float(speed), "volume": 1.0, "pitch": int(pitch)}}
            await ws.send(json.dumps(init, ensure_ascii=False))
            audio = bytearray()
            while True:
                msg = await asyncio.wait_for(ws.recv(), timeout=60)
                if isinstance(msg, bytes):
                    continue
                ev = json.loads(msg)
                name = ev.get("event")
                if name == "ready":
                    await ws.send(json.dumps({"event": "text", "content": text}, ensure_ascii=False))
                    await ws.send(json.dumps({"event": "close"}))
                elif name == "audio":
                    audio.extend(base64.b64decode(ev["audio"]))
                elif name == "error":
                    raise RuntimeError(f"豆包语音合成错误：{ev.get('error')}")
                elif name == "final" and ev.get("reason") == "TTS_STREAM_FINAL_REASON_CLOSED":
                    break
            if not audio:
                raise RuntimeError("豆包语音合成未返回音频数据")
            out_pcm.write_bytes(bytes(audio))


async def synth_all(tasks, raw, args):
    key = load_tts_key()
    sem = asyncio.Semaphore(3)

    async def one(t):
        prof = VOICE_PROFILES[t["speaker"]]
        base_id = t["id"].replace("/", "_")
        raw_wav = raw / (base_id + ".wav")
        if args.resume and raw_wav.exists() and raw_wav.stat().st_size > 1000:
            t["measured"] = probe_duration(raw_wav)
            return
        pcm = raw / (base_id + ".pcm")
        tmp_wav = raw / (base_id + ".tmp.wav")
        max_dur = max(0.8, t["max_dur"])
        speed = float(prof["speed"])
        best = None
        for attempt in range(6):
            await synth_volc_pcm(key, t["text"], prof["voice"], speed, prof["pitch"], pcm, sem)
            run([str(FFMPEG), "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(TTS_SR), "-ac", "1",
                 "-i", str(pcm), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(tmp_wav)])
            d = probe_duration(tmp_wav)
            best = (tmp_wav, speed, d)
            if d <= max_dur - 0.05:
                break
            # 时长超出镜头窗口时自动略提速；保持同一角色音色，尽量小幅度调整
            need = max(0.04, 1.0 - max_dur / d)
            speed = min(2.0, round(speed + max(0.05, need * 1.05), 3))
        tmp_wav, speed, d = best
        tmp_wav.replace(raw_wav)
        try:
            pcm.unlink(missing_ok=True)
        except Exception:
            pass
        t["measured"] = d
        t["used_speed"] = speed

    await asyncio.gather(*(one(t) for t in tasks))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()
    events = json.loads((BASE / "dialogue_events.json").read_text(encoding="utf-8"))
    outdir = BASE / "audio/voice"
    raw = outdir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    tasks = []
    for e in events:
        chunks = join_text(e["text"])
        cs = e.get("chunk_starts") if isinstance(e.get("chunk_starts"), list) else None
        shot_end = float(e.get("shot_end", float(e["start"]) + 5.0))
        for ci, chunk in enumerate(chunks):
            tid = e["id"] + (f"_p{ci+1}" if len(chunks) > 1 else "")
            cstart = float(cs[ci]) if cs and ci < len(cs) else (float(e["start"]) + ci * 0.75)
            if ci + 1 < len(chunks):
                nxt = float(cs[ci + 1]) if cs and ci + 1 < len(cs) else cstart + 2.5
                max_dur = max(0.8, nxt - cstart - 0.10)
            else:
                max_dur = max(0.8, shot_end - cstart - 0.10)
            tasks.append(dict(id=tid, event=e["id"], chunk_index=ci, total_chunks=len(chunks),
                              voice=VOICE_PROFILES[e["speaker"]]["voice"], speaker=e["speaker"],
                              text=chunk, phone=bool(e.get("phone")), start=cstart, max_dur=max_dur))
    print(f"dialogue tasks: {len(tasks)}; 豆包语音合成3.0 voices: " +
          ", ".join(f"{k}={v['voice']}" for k, v in VOICE_PROFILES.items()), flush=True)
    asyncio.run(synth_all(tasks, raw, args))
    duration = float(json.loads((BASE / "project.json").read_text(encoding="utf-8"))["target_duration_seconds"])
    n = round(duration * SR)
    stem = np.zeros((n, 2), np.float32)
    report = []
    for t in tasks:
        raw_path = raw / (t["id"].replace("/", "_") + ".wav")
        proc = outdir / ("proc_" + raw_path.name)
        af = ["aresample=48000", "aformat=sample_fmts=fltp:channel_layouts=stereo", "highpass=f=70"]
        if t["phone"]:
            # 录音/电话声线只做轻微带宽处理，保持同一豆包声线可辨
            af += ["highpass=f=180", "lowpass=f=6000", "acompressor=threshold=0.08:ratio=2.5:attack=5:release=60"]
        run([str(FFMPEG), "-y", "-loglevel", "error", "-i", str(raw_path), "-af", ",".join(af),
             "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(proc)])
        rate_hz, data = wavfile.read(str(proc))
        if rate_hz != SR:
            raise RuntimeError("resample failed")
        x = data.astype(np.float32) / 32768.0
        if x.ndim == 1:
            x = np.column_stack([x, x])
        at = max(0.0, float(t["start"]))
        i0 = round(at * SR)
        i1 = min(n, i0 + len(x))
        if i1 > i0:
            stem[i0:i1] += x[:i1 - i0]
        report.append(dict(id=t["id"], event=t["event"], speaker=t["speaker"], voice=t["voice"], text=t["text"],
                           start_seconds=at, duration_seconds=round(len(x) / SR, 3),
                           max_duration_seconds=round(t["max_dur"], 3), used_speed=t.get("used_speed"),
                           phone=t["phone"], raw=str(raw_path.relative_to(BASE)), processed=str(proc.relative_to(BASE))))
    peak = float(np.max(np.abs(stem))) if stem.size else 0
    if peak > 0.95:
        stem *= 0.95 / peak
    out = BASE / "audio/dialogue.wav"
    wavfile.write(str(out), SR, (np.clip(stem, -1, 1) * 32767).astype(np.int16))
    (BASE / "audio/dialogue_report.json").write_text(json.dumps({
        "method": "火山方舟/豆包语音合成大模型 3.0（WebSocket 双向流式 TTS，PCM 24k→48k）；统一后期配音底稿 (V5)",
        "model": "doubao-seed-tts-3.0",
        "voices": {k: v["label"] + f" [{v['voice']}]" for k, v in VOICE_PROFILES.items()},
        "duration_seconds": duration, "sample_rate": SR, "lines": report,
        "note": "同一角色固定同一豆包 3.0 音色；S1 全部旁白/低语/录音均使用悬疑解说男声；未使用 SAPI。",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out} with {len(report)} lines; duration {duration}s", flush=True)


if __name__ == "__main__":
    main()
