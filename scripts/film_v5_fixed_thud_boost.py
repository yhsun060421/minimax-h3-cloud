#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在 film_v4_audio.py mix 之后执行：把 116.68s 的奖杯“咚”相对整条混音额外放大 2.0 倍（总约 3 倍），
并做 0.85 限幅保护（保证 AAC 后真峰值≤-1 dBTP）。每次重新 mix 后需重新运行本脚本。"""
import json, subprocess
from pathlib import Path
import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "data/film-projects/white-gloves-v5-fixed"
FFMPEG = str((ROOT / "tools/ffmpeg/bin/ffmpeg.exe").resolve())
SR = 48000
EXTRA_GAIN = 2.0   # 叠加在原 sfx 内 1x 闷响之上，总约 3x

sr, mix = wavfile.read(str(FIX / "audio/mix.wav"))
mix = mix.astype(np.float32) / 32768.0
sr2, thud = wavfile.read(str(FIX / "audio/trophy_thud.wav"))
thud = thud.astype(np.float32) / 32768.0
assert sr == sr2 == SR
i0 = round(116.68 * SR); L = min(len(thud), len(mix) - i0)
mix[i0:i0 + L] += thud[:L] * EXTRA_GAIN
raw = FIX / "tmp" / "mix_thud_raw.wav"
wavfile.write(str(raw), SR, (np.clip(mix, -1, 1) * 32767).astype(np.int16))
tmp = FIX / "tmp" / "mix_thud_lim.wav"
subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(raw), "-af",
                "alimiter=limit=0.85:attack=5:release=60:level=false",
                "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(tmp)], check=True)
tmp.replace(FIX / "audio/mix.wav"); raw.unlink(missing_ok=True)
(FIX / "audio/thud_boost_report.json").write_text(json.dumps({
    "thud_time_seconds": 116.68, "extra_gain_linear": EXTRA_GAIN,
    "total_approx_gain": 1 + EXTRA_GAIN, "limiter": "alimiter=limit=0.85:attack=5:release=60:level=false",
    "note": "在原 sfx 1x 闷响基础上叠加 2x；最终混音峰值被限幅到 0.85",
}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("thud boosted by extra", EXTRA_GAIN, "-> total ~", 1 + EXTRA_GAIN)
