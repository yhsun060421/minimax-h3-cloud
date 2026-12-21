#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the V4 unified post-production dialogue stem with fixed per-role Windows SAPI voices.
S1 Lin Mo (monologue + recorded line) always uses Microsoft Kangkang at one setting; S2 wife always Huihui;
S4 neighbour always Yaoyao; S3 police uses Kangkang pitch-processed lower for distinction.
"""
import argparse, json, re, subprocess, sys, wave
from pathlib import Path
import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'data/film-projects/white-gloves-v4'
FFMPEG = ROOT / 'tools/ffmpeg/bin/ffmpeg.exe'
FFPROBE = ROOT / 'tools/ffmpeg/bin/ffprobe.exe'
SR = 48000


def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode: raise RuntimeError(' '.join(map(str, cmd)) + '\n' + r.stderr[-2000:])
    return r


def join_text(text):
    text = text.replace('〔停顿〕', '|').replace('……', '，').replace('.....', '，').strip()
    return [x.strip('，, ') for x in text.split('|') if x.strip('，, ')]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--resume', action='store_true')
    args = ap.parse_args()
    events = json.loads((BASE / 'dialogue_events.json').read_text(encoding='utf-8'))
    outdir = BASE / 'audio/voice'
    raw = outdir / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    tasks = []
    for e in events:
        chunks = join_text(e['text'])
        for ci, chunk in enumerate(chunks):
            tid = e['id'] + (f'_p{ci+1}' if len(chunks) > 1 else '')
            cs = e.get('chunk_starts')
            cstart = float(cs[ci]) if isinstance(cs, list) and ci < len(cs) else (float(e['start']) + ci * 0.75)
            tasks.append(dict(id=tid, event=e['id'], chunk_index=ci, total_chunks=len(chunks), voice=e['voice'],
                              speaker=e['speaker'], text=chunk, speech_rate=(-1 if e['speaker'] == 'S1' else 0),
                              phone=bool(e.get('phone')), start=cstart))
    # Write a single PowerShell job that synthesizes all missing raw lines with System.Speech.
    ps = []
    ps.append('Add-Type -AssemblyName System.Speech')
    ps.append('$s = New-Object System.Speech.Synthesis.SpeechSynthesizer')
    for t in tasks:
        target = (raw / (t['id'].replace('/','_') + '.wav')).as_posix()
        if args.resume and Path(target).exists() and Path(target).stat().st_size > 1000:
            continue
        txt = t['text'].replace("'", "''")
        voice = t['voice']
        rate = t['speech_rate']
        ps.append("$s.SelectVoice('%s'); $s.Rate = %d; $s.Volume = 100; $s.SetOutputToWaveFile('%s'); $s.Speak('%s'); $s.SetOutputToNull()" % (voice, rate, target, txt))
    ps.append('$s.Dispose()')
    ps_path = ROOT / 'tmp' / 'v4_tts.ps1'
    ps_path.parent.mkdir(exist_ok=True)
    ps_path.write_text('\n'.join(ps) + '\n', encoding='utf-8-sig')
    print(f'dialogue tasks: {len(tasks)}; synthesizing missing raw lines', flush=True)
    if any("SetOutputToWaveFile" in x for x in ps):
        r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ps_path)], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr[-1500:], flush=True)
            raise SystemExit(f'PowerShell TTS failed rc={r.returncode}')
    # Build full timeline stem
    duration = float(json.loads((BASE / 'project.json').read_text(encoding='utf-8'))['target_duration_seconds'])
    n = round(duration * SR)
    stem = np.zeros((n, 2), np.float32)
    report = []
    for t in tasks:
        raw_path = raw / (t['id'].replace('/','_') + '.wav')
        proc = outdir / ('proc_' + raw_path.name)
        af = ['aresample=48000', 'aformat=sample_fmts=fltp:channel_layouts=stereo', 'highpass=f=70']
        if t['speaker'] == 'S3':
            # distinct lower pitch police voice (about -1.9 semitones), consistent tempo
            af = ['aresample=48000', 'aformat=sample_fmts=fltp:channel_layouts=stereo', 'asetrate=43200', 'aresample=48000', 'atempo=1.111111', 'highpass=f=70']
        if t['phone']:
            af += ['highpass=f=320', 'lowpass=f=3300', 'acompressor=threshold=0.07:ratio=3:attack=5:release=60', 'volume=1.0']
        run([str(FFMPEG), '-y', '-i', str(raw_path), '-af', ','.join(af), '-ar', str(SR), '-ac', '2', '-c:a', 'pcm_s16le', str(proc)])
        rate, data = wavfile.read(str(proc))
        if rate != SR: raise RuntimeError('resample failed')
        x = data.astype(np.float32) / 32768.0
        if x.ndim == 1: x = np.column_stack([x, x])
        at = max(0.0, float(t['start']))
        i0 = round(at * SR); i1 = min(n, i0 + len(x))
        if i1 > i0: stem[i0:i1] += x[:i1-i0]
        report.append(dict(id=t['id'], event=t['event'], speaker=t['speaker'], voice=t['voice'], text=t['text'],
                           start_seconds=at, duration_seconds=round(len(x)/SR, 3), phone=t['phone'],
                           raw=str(raw_path.relative_to(BASE)), processed=str(proc.relative_to(BASE))))
    peak = float(np.max(np.abs(stem))) if stem.size else 0
    if peak > 0.95: stem *= 0.95 / peak
    out = BASE / 'audio/dialogue.wav'
    wavfile.write(str(out), SR, (np.clip(stem, -1, 1) * 32767).astype(np.int16))
    (BASE / 'audio/dialogue_report.json').write_text(json.dumps({
        'method': 'Windows System.Speech fixed per-role voices; unified post-production dialogue stem',
        'voices': {'S1': 'Microsoft Kangkang (single fixed setting for all monologue + recorded line)',
                   'S2': 'Microsoft Huihui', 'S3': 'Microsoft Kangkang shifted lower', 'S4': 'Microsoft Yaoyao'},
        'duration_seconds': duration, 'sample_rate': SR, 'lines': report,
        'note': 'Voice consistency by construction: one fixed TTS voice/setting per role; no random voice sampling.'
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'wrote {out} with {len(report)} lines; duration {duration}s', flush=True)


if __name__ == '__main__':
    main()
