#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Detached V4 cloud/video batch: wait for keyframes+G01, then all remaining shots, bridges, assemble, mix, final compose."""
import json, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'data/film-projects/white-gloves-v4'
PROJECT = 'white-gloves-v4'
PY = str(ROOT / '.venv/Scripts/python.exe')


def log(msg):
    print(f'[{time.strftime("%H:%M:%S")}] {msg}', flush=True)


def run(args, name):
    log('RUN ' + ' '.join(args))
    with (ROOT / 'logs' / f'film-v4-{name}.log').open('w', encoding='utf-8') as f:
        rc = subprocess.call([PY] + args, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT)
    log(f'{name} rc={rc}')
    return rc


def manifest_has(sid):
    try:
        d = json.loads((BASE / 'clips/manifest.json').read_text(encoding='utf-8'))
        ent = d.get(sid, {})
        v = ent.get('video') or (ent.get('output') or {}).get('path')
        return bool(v and Path(v).is_file())
    except Exception:
        return False


def main():
    log('V4 batch scheduler started')
    # wait up to 40 minutes for all 48 keyframes
    deadline = time.time() + 2400
    while time.time() < deadline:
        n = len(list((BASE / 'keyframes').glob('G??_*.png')))
        if n >= 48:
            break
        time.sleep(10)
    n = len(list((BASE / 'keyframes').glob('G??_*.png')))
    log(f'keyframes present: {n}')
    if n < 48:
        log('ERROR keyframes incomplete'); return 1
    # generate all 24 shots sequentially (resume skips already validated clips)
    rc = run(['scripts/film_v2_core.py', '--project', PROJECT, 'shots', '--workers', '1', '--resume'], 'shots')
    if rc != 0:
        log('shots failed; stopping'); return 1
    rc = run(['scripts/film_v2_core.py', '--project', PROJECT, 'bridges', '--workers', '1', '--resume'], 'bridges')
    if rc != 0:
        log('bridges failed; stopping'); return 1
    rc = run(['scripts/film_v2_core.py', '--project', PROJECT, 'assemble-picture'], 'assemble')
    if rc != 0:
        log('assemble failed; stopping'); return 1
    rc = run(['scripts/film_v4_audio.py', '--project', PROJECT, '--voice', str(BASE / 'audio/dialogue.wav'), 'mix'], 'mix')
    if rc != 0:
        log('mix failed; stopping'); return 1
    overlay = BASE / 'text/overlay/overlay_ink_v3_hero.mov'
    if not overlay.is_file() or not (BASE / 'text/overlay/overlay_ink_v3_hero.mov.manifest.json').is_file():
        rc = run(['scripts/film_v2_ink.py', '--project', PROJECT], 'overlay')
        if rc != 0:
            log('overlay failed; stopping'); return 1
    rc = run(['scripts/film_v2_overlay.py', 'compose', '--project', PROJECT,
              '--base', str(BASE / 'output/base_picture.mp4'),
              '--overlay', str(overlay),
              '--audio', str(BASE / 'audio/mix.wav'),
              '--output', str(BASE / 'output/white-gloves-v4.mp4')], 'compose')
    log(f'compose rc={rc}; V4 batch finished')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
