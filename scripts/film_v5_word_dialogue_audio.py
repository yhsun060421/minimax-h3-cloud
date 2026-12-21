#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 Word《最终版-白手套_剧本与24镜分镜表(2).docx》提取全部人物台词，
复用 V5 最终版的豆包语音合成大模型 3.0 声线与情绪提示词批量生成录音文件，
输出到项目内目录并打包到项目根目录 zip；不修改任何成片。"""
from __future__ import annotations
import asyncio
import base64
import json
import re
import subprocess
import uuid
import zipfile
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/film-projects/white-gloves-word-dialogue"
WAVS = OUT / "wav"
RAW = OUT / "raw"
VOLC_CFG = ROOT / "config/volcengine/config.json"
FFMPEG = str((ROOT / "tools/ffmpeg/bin/ffmpeg.exe").resolve())
FFPROBE = str((ROOT / "tools/ffmpeg/bin/ffprobe.exe").resolve())
TTS_SR, SR = 24000, 48000
ZIP_PATH = ROOT / "白手套_V5_全人物台词录音.zip"

VOICES = {
    "S1": dict(voice="multi_male_xuanyijieshuo_v3_uranus_bigtts", speed=1.0, pitch=-2,
               label="林默：豆包语音合成3.0 悬疑解说（约30岁低沉男声）"),
    "S2": dict(voice="multi_female_zhixingnv_v3_uranus_bigtts", speed=1.0, pitch=0,
               label="妻子：豆包语音合成3.0 知性女声"),
    "S3": dict(voice="multi_male_yizhipiannan_v3_uranus_bigtts", speed=1.0, pitch=-3,
               label="警察：豆包语音合成3.0 译制片男（降调）"),
    "S4": dict(voice="multi_female_wenrouxiaoya_v3_uranus_bigtts", speed=0.94, pitch=-2,
               label="老奶奶：豆包语音合成3.0 温柔小雅（慈祥明亮）"),
}

_COMMON_S1 = "低沉沙哑的成年男性声线，气息感强，带轻微喘息与压抑的悲伤，悬疑独白，情绪有起伏，不要平铺直叙；全片林默旁白与录音保持同一声线"
_COMMON_S2 = "年轻成年女性，真实情绪起伏，紧张、恐惧、颤抖或压抑愤怒，带情绪铺垫，不要平铺直叙；全片妻子保持同一声线与音色"

# 台词取自 Word 分镜表最终“台词”列（G03/G07/G17 以表内最终措辞为准；〔停顿〕转为真实停顿）
LINES = [
    dict(id="G01", speaker="S1", text="她把凶手的声音，留下来了。", tts="[sighs][sad]她把凶手的声音，留下来了。",
         instructions=[_COMMON_S1]),
    dict(id="G02", speaker="S1", text="只要来过，就会留下痕迹。", tts="[tired][sad]只要来过，就会留下痕迹。",
         instructions=[_COMMON_S1]),
    dict(id="G03", speaker="S1", text="别怕，我会找到他的。", tts="[whispering][sad]别怕，我会找到他的。",
         instructions=[_COMMON_S1, "贴近耳边轻语，声音压低、温柔而克制，带悲伤与安抚感"]),
    dict(id="G04", speaker="S1", text="我的工作，就是把它们找出来。", tts="[sad][tired]我的工作，就是把它们找出来。",
         instructions=[_COMMON_S1]),
    dict(id="G06", speaker="S4", text="小林，又麻烦你了。", tts="[happy]小林，又麻烦你了。",
         instructions=["慈祥、和蔼、亲切的老奶奶，约七十岁，声音明亮温暖、中气足、带笑意，像对自家晚辈说话，吐字清晰，不要低沉发闷、不要含糊"]),
    dict(id="G07", speaker="S1", text="她总说，做过的事都会留下痕迹。", tts="[sad][tired]她总说，做过的事都会留下痕迹。",
         instructions=[_COMMON_S1]),
    dict(id="G08", speaker="S2", text="林默", tts="[sad][trembling]林默……", speed=0.92,
         instructions=[_COMMON_S2, "录音里轻声叫丈夫的名字，声音发颤、带不安，尾音停顿收住"]),
    dict(id="G12", speaker="S1", text="没事。", tts="[tired]没事。", instructions=[_COMMON_S1]),
    dict(id="G13", speaker="S2", text="真相，总得有人说出来。", tts="[sighs][sad]真相，总得有人说出来。", speed=0.95,
         instructions=[_COMMON_S2, "先轻轻叹息再开口，压低声音，疲惫而克制，像独自录音留证的独白，情绪有铺垫，不要平铺直叙"]),
    dict(id="G14", speaker="S1", text="她到最后，还相信我。", tts="[sighs][sad]她到最后，还相信我。",
         instructions=[_COMMON_S1]),
    dict(id="G16", speaker="S1", text="最难找的，是那些被忽略的东西。", tts="[tired][sad]最难找的，是那些被忽略的东西。",
         instructions=[_COMMON_S1]),
    dict(id="G17", speaker="S2", text="林默，我一直相信你。", tts="[sad][trembling]林默，我一直相信你。", speed=0.95,
         instructions=[_COMMON_S2, "录音留证的语气，深情、疲惫、失望，叫名字后略作停顿再说后半句，自然不机械"]),
    dict(id="G18", speaker="S1", text="我是你丈夫。你敢举报我？",
         chunks=["[pants][sad]我是你丈夫。", "[angry][trembling]你敢举报我？"], pause=0.70,
         instructions=[_COMMON_S1, "先低沉缓慢带喘息，停顿后转为被揭穿后的愤怒与颤抖"]),
    dict(id="G19", speaker="S2", text="你替他们伪造物证，我全录下了。明早交给警方。",
         tts="[desperate][nervous][trembling]你替他们伪造物证，我全录下了。[angry]明早交给警方。", speed=1.08,
         instructions=[_COMMON_S2, "语速急促、气息急，压低声音但情绪紧张急切，带颤抖与压抑愤怒，像赶在被发现前快速说完；最后一句坚定"]),
    dict(id="G20", speaker="S2", text="放开我。", tts="[fearful][panicked][angry]放开我。", speed=1.05,
         instructions=[_COMMON_S2, "声音从压抑惊恐中爆出，带哭腔、喘息和挣扎感，情绪有层次，不要平铺直叙"]),
    dict(id="G22", speaker="S1", text="什么该留下，我分得清。", tts="[sad][tired]什么该留下，我分得清。",
         instructions=[_COMMON_S1]),
    dict(id="G23", speaker="S3", text="刚才楼上有人报警。你听见争吵了吗？", tts="刚才楼上有人报警。你听见争吵了吗？",
         instructions=["成年男性，低沉克制，严肃、沉稳，像到场问话的警察，自然有生活感，不要播音腔"]),
    dict(id="G24", speaker="S1", text="没有。楼上很安静。", tts="[sad]没有。楼上很安静。",
         instructions=[_COMMON_S1, "低沉克制、肯定而疲惫的独白，像对警察平静回答，语气自然"]),
]


def safe_name(text: str) -> str:
    # Windows 禁止字符清理；中文标点保留（。，？！……均合法）
    s = re.sub(r'[\\/:*?"<>|\r\n\t]', " ", text)
    s = re.sub(r"\s+", " ", s).strip().strip(".")
    if not s:
        raise ValueError("empty filename")
    return s + ".wav"


async def synth_pcm(key: str, text: str, voice: str, speed: float, pitch: int, instructions, sem):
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
                ev = json.loads(msg)
                name = ev.get("event")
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
            return bytes(audio)


def probe(path: Path) -> float:
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd))[:800] + "\n" + (r.stderr or r.stdout)[-1200:])
    return r


async def main():
    WAVS.mkdir(parents=True, exist_ok=True); RAW.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(VOLC_CFG.read_text(encoding="utf-8"))
    key = cfg.get("speechApiKey")
    sem = asyncio.Semaphore(3)
    report = []

    async def one(line):
        v = VOICES[line["speaker"]]
        speed = float(line.get("speed", v["speed"]))
        base = f"{line['id']}_{line['speaker']}"
        parts = line.get("chunks") or [line["tts"]]
        pcm_parts = []
        for i, txt in enumerate(parts):
            pcm = await synth_pcm(key, txt, v["voice"], speed, v["pitch"], line["instructions"], sem)
            pp = RAW / f"{base}_p{i}.pcm"; pp.write_bytes(pcm); pcm_parts.append(pp)
        # 拼接：单段直接；多段插入真实停顿
        if len(pcm_parts) == 1:
            raw_wav = WAVS / f".tmp_{base}.wav"
            run([FFMPEG, "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(TTS_SR), "-ac", "1",
                 "-i", str(pcm_parts[0]), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(raw_wav)])
        else:
            concat_wavs = []
            for i, pp in enumerate(pcm_parts):
                w = OUT / f".tmp_{base}_p{i}.wav"
                run([FFMPEG, "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(TTS_SR), "-ac", "1",
                     "-i", str(pp), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(w)])
                concat_wavs.append(w)
                if i + 1 < len(pcm_parts):
                    gap = OUT / f".tmp_{base}_gap.wav"
                    run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=stereo",
                         "-t", f"{float(line.get('pause', 0.6)):.3f}", "-c:a", "pcm_s16le", str(gap)])
                    concat_wavs.append(gap)
            raw_wav = WAVS / f".tmp_{base}.wav"
            concat = OUT / f".tmp_{base}_concat.txt"
            concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in concat_wavs), encoding="utf-8")
            run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat),
                 "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(raw_wav)])
        # 统一响度与峰值：-16 LUFS / -1.5 dBTP，48kHz 立体声 WAV
        fname = safe_name(line["text"])
        out_wav = WAVS / fname
        run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw_wav),
             "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)])
        raw_wav.unlink(missing_ok=True)
        for tmpf in OUT.glob(f".tmp_{base}*"):
            if tmpf.is_file(): tmpf.unlink(missing_ok=True)
        report.append(dict(id=line["id"], speaker=line["speaker"], voice=v["voice"], voice_label=v["label"],
                           text=line["text"], tts=line.get("tts") or " +pause+ ".join(line.get("chunks", [])),
                           file=out_wav.name, duration_seconds=round(probe(out_wav), 3)))

    await asyncio.gather(*(one(l) for l in LINES))
    report.sort(key=lambda r: r["id"])
    # 打包 zip（根目录交付）
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for r in report:
            zf.write(WAVS / r["file"], arcname=r["file"])
    (OUT / "manifest.json").write_text(json.dumps({
        "source": "v5素材/最终版-白手套_剧本与24镜分镜表(2).docx",
        "model": "doubao-seed-tts-3.0", "count": len(report),
        "voices": {k: v["label"] + f" [{v['voice']}]" for k, v in VOICES.items()},
        "zip": str(ZIP_PATH.resolve()), "lines": report,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("generated", len(report), "wavs; zip", ZIP_PATH, ZIP_PATH.stat().st_size, "bytes")
    for r in report:
        print(r["id"], r["speaker"], r["duration_seconds"], r["file"])


if __name__ == "__main__":
    asyncio.run(main())
