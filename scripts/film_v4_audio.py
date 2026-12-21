#!/usr/bin/env python3
"""Deterministic, original offline solo-violin score and audio post for White Gloves V4.

No network/model calls. Score seed and synthesis recipe are recorded in beat_map.json.
"""
from __future__ import annotations
import argparse, hashlib, json, math, re, shutil, subprocess, sys
from pathlib import Path

import numpy as np
import librosa
from scipy import signal
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
SR = 48000
SEED = 240124
BPM = 120.0
BUNDLED_BIN = ROOT / 'tools' / 'ffmpeg' / 'bin'


def _project_path(name: str) -> Path:
    p = Path(name)
    return p if p.is_absolute() or p.suffix.lower() == '.json' else ROOT / 'data' / 'film-projects' / name / 'project.json'


def _read_project(path: Path):
    data = json.loads(path.read_text(encoding='utf-8'))
    duration = float(data.get('format', {}).get('target_duration_seconds', data.get('target_duration_seconds', 124)))
    if duration <= 0: raise ValueError('target duration must be positive')
    return data, duration


def _sections(project, duration):
    sections = project.get('music', {}).get('sections') or [
        {'name':'intro','start':0,'end':12,'intensity':.14}, {'name':'build','start':12,'end':40,'intensity':.38},
        {'name':'escalation','start':40,'end':76,'intensity':.70}, {'name':'climax','start':76,'end':102,'intensity':1.0},
        {'name':'drop','start':102,'end':110,'intensity':.035}, {'name':'final','start':110,'end':124,'intensity':.78}]
    # Accept start/end or start_seconds/end_seconds, clamp to actual project duration.
    out=[]
    for s in sections:
        a=float(s.get('start', s.get('start_seconds',0))); b=float(s.get('end',s.get('end_seconds',duration)))
        a=max(0,min(duration,a)); b=max(a,min(duration,b))
        if b>a: out.append({'name':str(s.get('name','section')),'start':a,'end':b,'intensity':float(s.get('intensity',.5))})
    return out


def _write(path, x):
    x=np.asarray(x,dtype=np.float32); peak=float(np.max(np.abs(x))) if x.size else 0
    if peak>0.98: x*=0.98/peak
    wavfile.write(str(path),SR,(np.clip(x,-1,1)*32767).astype(np.int16))


def _stereo(x): return np.column_stack((x,x)).astype(np.float32)

def _env(n, attack=.01, release=.1):
    t=np.arange(n,dtype=np.float32)/SR
    return np.minimum(1,t/max(attack,1e-4))*np.minimum(1,(n/SR-t)/max(release,1e-4))

def _tone(freq, dur, rng, harmonics=(1,.3,.12), vibrato=0, detune=0):
    n=max(1,int(dur*SR)); t=np.arange(n,dtype=np.float32)/SR
    ph=2*np.pi*(freq*t + vibrato*np.sin(2*np.pi*4.1*t)/(2*np.pi*4.1))
    # bowed/string-like asymmetry, mild detuning and harmonic grit
    y=sum(float(a)*np.sin(ph*k + (detune*t if k==1 else 0)) for k,a in enumerate(harmonics,1))
    y += .055*rng.standard_normal(n).astype(np.float32)
    return y*_env(n,.12,min(.65,dur*.4))

def _place(dst, src, at, gain=1, pan=0):
    i=max(0,int(round(at*SR))); j=min(len(dst),i+len(src))
    if j<=i:return
    s=src[:j-i]*gain
    dst[i:j,0]+=s*math.sqrt((1-pan)*.5)*1.4142
    dst[i:j,1]+=s*math.sqrt((1+pan)*.5)*1.4142

def synth_score(duration, sections, seed=SEED):
    """Original deterministic solo-violin score: intermittent bowed phrases with rests, following plot intensity."""
    rng = np.random.default_rng(seed)
    n = round(duration * SR)
    mix = np.zeros((n, 2), np.float32)
    def midi(m): return 440.0 * 2 ** ((m - 69) / 12.0)
    def violin(freq, dur, vel, rng, tremolo=0.0, double_stop=False):
        length = max(64, int(dur * SR))
        t = np.arange(length, dtype=np.float32) / SR
        # Intonation drift + delayed vibrato characteristic of a solo bowed string
        vib_depth = 0.006 + 0.009 * min(1.0, dur / 1.8)
        vib = vib_depth * np.sin(2*np.pi*(5.05 + rng.uniform(-0.15, 0.15))*t + rng.uniform(0, 6.28)) * np.clip(t/0.28, 0, 1)
        phase = 2*np.pi*np.cumsum(freq*(1+vib))/SR
        harm = [1.0, 0.58, 0.39, 0.28, 0.2, 0.147, 0.11, 0.08, 0.06, 0.042]
        y = np.zeros(length, np.float32)
        for k, g in enumerate(harm, 1):
            if freq * k > 15000: break
            y += g * np.sin(k * phase + rng.uniform(0, 0.35))
        if double_stop:
            y2 = np.zeros(length, np.float32)
            p2 = 2*np.pi*np.cumsum(freq*1.4983*(1+vib*0.8))/SR
            for k, g in enumerate(harm[:6], 1):
                y2 += 0.55*g*np.sin(k*p2 + rng.uniform(0, 0.4))
            y += y2
        # rosin/bow noise and resonant body colour
        noise = rng.standard_normal(length).astype(np.float32)
        bow = signal.sosfilt(signal.butter(2, [1800, 7200], btype='bandpass', fs=SR, output='sos'), noise) * 0.06
        y += bow
        y = signal.sosfilt(signal.butter(2, [180, 5200], btype='bandpass', fs=SR, output='sos'), y)
        env = np.minimum(1, t/.12) * np.minimum(1, (dur-t)/.22) * np.clip(.75 + .25*np.sin(np.pi*np.clip(t/max(dur,1e-3),0,1)), .7, 1)
        if tremolo > 0:
            env *= (1 - tremolo) + tremolo * (0.5 + 0.5*np.sin(2*np.pi*(13.5 + rng.uniform(-1, 1))*t))
        return (y * env * vel).astype(np.float32)
    # Sad D-minor-ish palette, with occasional raised leading tone / chromatic neighbors.
    palette = [50, 53, 57, 58, 60, 62, 64, 65, 69, 70, 72, 74, 76, 77, 81, 84]
    phrase_shapes = [
        [0, 2, 1, 3, 2], [4, 3, 5, 4, 2, 1], [1, 3, 2, 6, 4, 3], [5, 4, 2, 1, 0],
        [2, 4, 3, 5, 8, 7, 4], [0, 1, 3, 2, 5, 4, 3, 2], [6, 5, 3, 4, 2, 1, 0],
        [3, 4, 5, 7, 6, 4, 2, 1], [8, 6, 5, 4, 3, 2, 0]
    ]
    for si, sec in enumerate(sections):
        a, b = max(0.0, float(sec['start'])), min(duration, float(sec['end']))
        if b <= a: continue
        I = max(0.0, min(1.0, float(sec.get('intensity', .4))))
        if I < 0.08: continue
        # Intermittent phrase schedule: phrase lengths and rests shrink with intensity.
        pos = a
        pi = 0
        while pos < b - 0.5:
            shape = phrase_shapes[(si * 3 + pi * 2) % len(phrase_shapes)]
            # pick phrase notes; low register for sparse sections, higher for tension
            base = 0 if I < .55 else 1
            notes = [palette[(base + ((idx * 3 + pi + si) % 10)) % len(palette)] + (12 if I > .72 and idx == len(shape)//2 else 0) for idx in shape]
            beat = 0.42 if I < .45 else 0.34
            for ni, note in enumerate(notes):
                dur = float(rng.uniform(0.42, 0.92) * (1.0 if I < .7 else 0.8))
                if pos + dur > b: break
                vel = (0.055 + 0.16 * I) * (0.82 + .18 * rng.random()) * (1.0 if ni == 0 else 0.87)
                trem = 0.55 if I > .8 else (0.25 if I > .6 else 0.0)
                y = violin(midi(note), dur, vel, rng, tremolo=trem, double_stop=(I > .78 and ni in (1, len(notes)//2)))
                pan = (-0.22 if pi % 2 else 0.18) + 0.07 * np.sin(ni * 1.7 + pi)
                _place(mix, y, pos, 1.0, pan)
                pos += dur + float(rng.uniform(0.01, 0.07))
            pi += 1
            # Deliberate silence between violin phrases (intermittent)
            if I < .35:
                rest = float(rng.uniform(1.4, 2.8))
            elif I < .65:
                rest = float(rng.uniform(0.55, 1.45))
            elif I < .85:
                rest = float(rng.uniform(0.22, 0.75))
            else:
                rest = float(rng.uniform(0.07, 0.35))
            if pi % 4 == 0 and I < .5: rest += 0.9
            pos += rest
    # Faint, sparse low pizzicato/solo bass-colour enters only at high-tension beats; never a continuous bed.
    for sec in sections:
        I = float(sec.get('intensity', 0)); a, b = float(sec['start']), float(sec['end'])
        if I < .65: continue
        for at in np.arange(math.ceil(a*2)/2, b, 2.0):
            length = int(0.24*SR); q = np.arange(length, dtype=np.float32)/SR
            f = 73.4 * np.exp(-q*3.2) + 36.0
            ph = 2*np.pi*np.cumsum(f)/SR
            hit = (np.sin(ph) + .15*np.sin(ph*2))*np.exp(-q*15)
            _place(mix, hit.astype(np.float32), float(at), .06 + .11*I, -0.15 if int(at*2) % 2 else 0.15)
    # Global gentle high-pass and conservative peak safety.
    mix = signal.sosfilt(signal.butter(2, 24, btype='highpass', fs=SR, output='sos'), mix, axis=0).astype(np.float32)
    peak = float(np.max(np.abs(mix))) if mix.size else 0
    if peak > 0: mix *= min(1.0, 0.9 / peak)
    return mix


def _cue_time(c):
    for k in ('start','start_seconds','time','at','offset_seconds'):
        if k in c:return float(c[k])
    return 0.0

def _cue_duration(c): return max(.08,float(c.get('duration',c.get('duration_seconds',1.0))))

def _make_sfx(kind,dur,rng):
    n=int(dur*SR); t=np.arange(n,dtype=np.float32)/SR; env=_env(n,.01,min(.3,dur*.65)); noise=rng.standard_normal(n).astype(np.float32)
    k=kind.lower()
    if 'heart' in k:
        y=np.zeros(n,np.float32)
        for at in (0,.18):
            ix=int(at*SR); m=min(n-ix,int(.14*SR)); q=np.arange(m)/SR
            y[ix:ix+m]+=(np.sin(2*np.pi*(58*np.exp(-q*18)+32)*q)*np.exp(-q*24)).astype(np.float32)
        return y*env
    if 'elect' in k or 'glitch' in k or 'tape' in k:
        y=signal.sosfilt(signal.butter(3,[700,11000],btype='bandpass',fs=SR,output='sos'),noise)
        gate=(np.sin(2*np.pi*(17 if 'glitch' in k else 6)*t)>-.15).astype(np.float32)
        return (y*gate*env*.5).astype(np.float32)
    if 'ink' in k or 'wet' in k or 'sub' in k or 'hit' in k or 'impact' in k:
        f=92*np.exp(-t*12)+30; return ((np.sin(2*np.pi*np.cumsum(f)/SR)+.3*np.sin(2*np.pi*np.cumsum(f*1.73)/SR))*np.exp(-t*7)*env).astype(np.float32)
    # whoosh / reverse: noise filter with crescendo then sharp tail
    y=signal.sosfilt(signal.butter(3,[250,8000],btype='bandpass',fs=SR,output='sos'),noise)
    shape=np.sin(np.linspace(0,np.pi/2,n,dtype=np.float32))**1.5
    return (y*shape*env*.65).astype(np.float32)


def _sfx_fade(stem, cue):
    n=len(stem); t=np.arange(n,dtype=np.float32)/SR; d=n/SR
    fi=max(0,float(cue.get('fade_in',0))); fo=max(0,float(cue.get('fade_out',0)))
    env=np.ones(n,np.float32)
    if fi: env*=np.minimum(1,t/max(fi,1e-4))
    if fo: env*=np.minimum(1,(d-t)/max(fo,1e-4))
    return stem*env

def _beat_analysis(bgm_path, designed_beats, bpm):
    rate, pcm=wavfile.read(str(bgm_path)); mono=pcm.astype(np.float32)
    if mono.ndim>1: mono=mono.mean(axis=1)
    mono/=32768.0 if pcm.dtype==np.int16 else max(1.0,float(np.max(np.abs(mono))))
    onset_env=librosa.onset.onset_strength(y=mono,sr=rate,hop_length=512,aggregate=np.median)
    detected=librosa.onset.onset_detect(onset_envelope=onset_env,sr=rate,hop_length=512,backtrack=False,units='time')
    detected=[float(x) for x in detected]
    tolerance=.10
    aligned=[min((abs(x-b) for b in designed_beats),default=float('inf'))<=tolerance for x in detected]
    # Recall is evaluated against strong designed beats only; low-level suspense beats are intentionally sparse.
    expected=[b for i,b in enumerate(designed_beats) if i%2==0]
    recalled=[min((abs(b-x) for x in detected),default=float('inf'))<=tolerance for b in expected]
    return {'method':'independent librosa onset-strength/onset_detect analysis','hop_length_samples':512,'tolerance_seconds':tolerance,'detected_onset_count':len(detected),'detected_onsets_seconds':[round(x,4) for x in detected], 'detected_onset_grid_precision':round(sum(aligned)/len(aligned),4) if aligned else 0.0,'strong_grid_beat_recall':round(sum(recalled)/len(recalled),4) if recalled else 0.0,'strong_grid_beat_count':len(expected),'interpretation':'Empirical onset alignment against designed 120 BPM grid; precision/recall are not subjective musical-quality scores.'}

def prepare(path):
    project,duration=_read_project(path); out=path.parent/'audio'; out.mkdir(parents=True,exist_ok=True)
    sections=_sections(project,duration); seed=int(project.get('music',{}).get('seed',SEED)); bgm=synth_score(duration,sections,seed=seed); bgmp=out/'bgm.wav'; _write(bgmp,bgm)
    cues=project.get('sfx_cues',[]); cue_dir=path.parent/'audio'/'sfx'; cue_dir.mkdir(exist_ok=True); rng=np.random.default_rng(seed+1); placed=np.zeros((round(duration*SR),2),np.float32); entries=[]
    for i,c in enumerate(cues):
        kind=str(c.get('type',c.get('kind','whoosh'))); at=_cue_time(c); d=min(_cue_duration(c),max(.08,duration-at)); ident=re.sub(r'[^A-Za-z0-9_-]+','_',str(c.get('id',f'{i+1:03d}_{kind}'))).strip('_')
        stem=_sfx_fade(_make_sfx(kind,d,rng),c); gain=10**(float(c.get('level_db',0))/20)
        # Follow the project manifest's source path exactly; prevent writing outside this project.
        source=Path(c.get('source',f'audio/sfx/{ident}.wav'))
        file=(path.parent/source).resolve() if not source.is_absolute() else source.resolve()
        try:file.relative_to(path.parent.resolve())
        except ValueError: raise ValueError(f'SFX source must remain inside project directory: {source}')
        file.parent.mkdir(parents=True,exist_ok=True); _write(file,_stereo(stem*gain)); _place(placed,stem,at,gain,float(c.get('pan',0)))
        entries.append({'id':ident,'type':kind,'start':at,'duration':d,'level_db':float(c.get('level_db',0)),'file':str(file.relative_to(path.parent)).replace('\\','/'),'license':c.get('license','original deterministic synthesis')})
    _write(out/'sfx.wav',placed)
    # Continuous restrained rain/room tone bed.
    ambient_rng=np.random.default_rng(seed+2); noise=ambient_rng.standard_normal(len(bgm)).astype(np.float32)
    rain=signal.sosfilt(signal.butter(3,[350,9000],btype='bandpass',fs=SR,output='sos'),noise)*.018
    rain += (.012*np.sin(2*np.pi*47*np.arange(len(bgm),dtype=np.float32)/SR)).astype(np.float32)
    _write(out/'ambient.wav',_stereo(rain))
    beats=[round(float(x),6) for x in np.arange(0,duration,60/BPM)]; downbeats=[round(float(x),6) for x in np.arange(0,duration,2.0)]
    analysis=_beat_analysis(bgmp,beats,BPM)
    beat_map={'source':'audio/bgm.wav','source_sha256':hashlib.sha256(bgmp.read_bytes()).hexdigest(),'duration_seconds':duration,'sample_rate':SR,'channels':2,'bpm':BPM,'beat_period_seconds':.5,'beats':beats,'downbeats':downbeats,'sections':sections,
      'beat_confidence':{'value':analysis['detected_onset_grid_precision'],'method':'independent librosa onset analysis versus deterministic designed beat grid','meaning':'measured fraction of detected onsets within 100 ms of a designed beat; not subjective musical-quality confidence','independent_analysis':analysis},
      'synthesis':{'method':'original deterministic Python synthesis (NumPy/SciPy); no samples, external music, generative service or API','seed':seed,'recipe':'intermittent solo-violin bowed phrases with vibrato, rosin noise, double stops and tremolo; silence between phrases; sparse low pizzicato colours only in high-tension sections; intensities follow project.music.sections; solo violin is the main background instrument'},'sfx':entries,'ambient':'audio/ambient.wav'}
    beat_path=out/'beat_map.json'; beat_path.write_text(json.dumps(beat_map,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    # Archive short, deterministic section previews and a manifest with hashes for review.
    preview_dir=out/'previews'; preview_dir.mkdir(parents=True,exist_ok=True); rate,pcm=wavfile.read(str(bgmp)); preview_entries=[]
    for sec in sections:
        begin=float(sec['start']); length=min(12.0,float(sec['end'])-begin); i0=round(begin*rate); i1=min(len(pcm),i0+round(length*rate))
        preview=preview_dir/f"{sec['name']}.wav"; wavfile.write(str(preview),rate,pcm[i0:i1])
        preview_entries.append({'name':sec['name'],'start_seconds':begin,'duration_seconds':(i1-i0)/rate,'file':preview.relative_to(path.parent).as_posix(),'sha256':hashlib.sha256(preview.read_bytes()).hexdigest()})
    report={'project_id':project.get('id',path.parent.name),'duration_seconds':duration,'seed':seed,'bgm':{'path':'audio/bgm.wav','sha256':hashlib.sha256(bgmp.read_bytes()).hexdigest(),'bytes':bgmp.stat().st_size},'beat_map':{'path':'audio/beat_map.json','sha256':hashlib.sha256(beat_path.read_bytes()).hexdigest(),'designed_beats':len(beats),'downbeats':len(downbeats),'bpm':BPM,'librosa_onset_analysis':analysis},'sfx_count':len(entries),'sfx_sources':[e['file'] for e in entries],'ambient_path':'audio/ambient.wav','previews':preview_entries,'voice_policy':project.get('provenance',{}).get('voice_policy','Native performances remain on generated clips; no TTS or voice cloning performed.'),'limitations':['Mix deferred until core native diegetic audio stem/output timeline is available.']}
    report_path=out/'prepare_report.json'; report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Prepared {duration:.3f}s BGM, {len(beats)} designed beats, {len(entries)} independent SFX cues, {len(preview_entries)} archived previews -> {out}')

def _resolve_tool(name):
    found=shutil.which(name)
    if found:return found
    bundled=BUNDLED_BIN/f'{name}.exe'
    if bundled.exists():return str(bundled)
    raise RuntimeError(f'{name} not found on PATH or in {BUNDLED_BIN}')
def _ffmpeg(): return _resolve_tool('ffmpeg')
def _ffprobe(): return _resolve_tool('ffprobe')

def _run(cmd):
    r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    if r.returncode: raise RuntimeError(f"command failed ({r.returncode}): {r.stderr[-2500:]}")
    return r.stderr

def _probe_duration(p):
    try: ffprobe=_ffprobe()
    except RuntimeError:return None
    try:return float(subprocess.check_output([ffprobe,'-v','error','-show_entries','format=duration','-of','csv=p=0',str(p)],text=True).strip())
    except Exception:return None

def _diegetic(path,duration,out):
    """Extract and timeline-place native clip audio; manifest entries may be explicit."""
    entries=[]; proj,_=_read_project(path); base=path.parent
    for candidate in (base/'output'/'diegetic_audio.wav',base/'audio'/'stems'/'diegetic.wav',base/'audio'/'diegetic.wav',base/'audio'/'native.wav'):
        if candidate.exists():
            shutil.copyfile(candidate,out)
            return [{'file':str(candidate),'start':0,'duration':_probe_duration(candidate),'source':'pre-mixed core diegetic stem; timeline not mixed again'}]
    timeline=proj.get('timeline',{})
    segs=(timeline.get('segments') or timeline.get('units') or []) if isinstance(timeline,dict) else timeline if isinstance(timeline,list) else []
    if not segs:
        # Conservative discovery order; only generated clips/bridges, never source/reference photos.
        cursor=0.0
        for folder in ('clips','bridges'):
            for media_path in sorted((base/folder).rglob('*.mp4')) if (base/folder).exists() else []:
                media_duration=_probe_duration(media_path) or 0.0
                entries.append({'file':str(media_path),'start':cursor,'_duration':media_duration})
                cursor+=media_duration
    else:
        for s in segs:
            media=s.get('file',s.get('video',s.get('path')))
            if media: entries.append({'file':str((base/media) if not Path(media).is_absolute() else media),'start':float(s.get('start',s.get('start_seconds',0)))})
    valid=[]
    for e in entries:
        p=Path(e['file']); p=p if p.is_absolute() else base/p
        if p.exists():
            d=_probe_duration(p) or max(0,duration-e['start']); valid.append((p,e['start'],d))
    if not valid:
        # User may provide pre-extracted native/dialogue stem.
        for candidate in (base/'audio'/'diegetic.wav',base/'audio'/'native.wav'):
            if candidate.exists(): shutil.copyfile(candidate,out); return [{'file':str(candidate),'start':0,'duration':_probe_duration(candidate)}]
        return []
    # ffmpeg filter graph extracts audio and delays each stream; silent video streams are ignored.
    cmd=[_ffmpeg(),'-y']
    for p,_,_ in valid:cmd+=['-i',str(p)]
    filters=[]
    for i,(_,at,_) in enumerate(valid):
        ms=max(0,round(at*1000)); filters.append(f'[{i}:a]aresample={SR},aformat=sample_fmts=fltp:channel_layouts=stereo,volume=1,adelay={ms}|{ms}[a{i}]')
    labels=''.join(f'[a{i}]' for i in range(len(valid)))
    filters.append(f'{labels}amix=inputs={len(valid)}:duration=longest:normalize=0,atrim=duration={duration},apad=whole_dur={duration}[out]')
    cmd+=['-filter_complex',';'.join(filters),'-map','[out]','-ar',str(SR),'-ac','2','-t',str(duration),str(out)]
    _run(cmd)
    return [{'file':str(p),'start':a,'duration':d} for p,a,d in valid]

def _loudness_metrics(p):
    # Approximate RMS/peak report from decoded PCM; final compliance is measured by loudnorm pass.
    rate,x=wavfile.read(str(p)); f=x.astype(np.float32)/(32768 if x.dtype==np.int16 else 1)
    rms=float(np.sqrt(np.mean(f*f))); peak=float(np.max(np.abs(f)))
    return {'sample_rate':int(rate),'channels':1 if f.ndim==1 else int(f.shape[1]),'duration_seconds':len(f)/rate,'rms_dbfs':round(20*math.log10(max(rms,1e-12)),2),'sample_peak_dbfs':round(20*math.log10(max(peak,1e-12)),2)}

def _block_rms(path, block_seconds=.1):
    rate,x=wavfile.read(str(path)); f=x.astype(np.float32)/(32768 if x.dtype==np.int16 else 1)
    if f.ndim>1:f=np.sqrt(np.mean(f*f,axis=1))
    block=max(1,round(rate*block_seconds)); count=len(f)//block
    return np.sqrt(np.mean(f[:count*block].reshape(count,block)**2,axis=1)) if count else np.array([],dtype=np.float32)

def mix(path,voice=None):
    project,duration=_read_project(path); audio=path.parent/'audio'; audio.mkdir(exist_ok=True); stems=audio/'stems'; stems.mkdir(exist_ok=True)
    if not (audio/'bgm.wav').exists(): prepare(path)
    native=stems/'diegetic.wav'; native_entries=_diegetic(path,duration,native)
    if not native_entries: raise RuntimeError('Native diegetic audio is unavailable; run the local core assemble step first. Refusing to create a silent/replacement performance.')
    # Match native stem to exact project duration and common PCM format.
    normalized_native=stems/'diegetic_normalized.wav'
    _run([_ffmpeg(),'-y','-i',str(native),'-af',f'aresample={SR},aformat=sample_fmts=s16:channel_layouts=stereo,apad=whole_dur={duration},atrim=duration={duration}','-ar',str(SR),'-ac','2',str(normalized_native)])
    native=normalized_native
    inputs=[audio/'bgm.wav',native,audio/'sfx.wav',audio/'ambient.wav']; cmd=[_ffmpeg(),'-y']
    for p in inputs:cmd+=['-i',str(p)]
    voice_path=Path(voice).resolve() if voice else None
    if voice_path:
        if not voice_path.exists():raise FileNotFoundError(voice_path)
        cmd+=['-i',str(voice_path)]
    key_index=4 if voice_path else None
    filters=['[1:a]aresample=48000,alimiter=limit=0.95[native]','[0:a]aresample=48000[bgm]']
    if voice_path:
        filters.append('[4:a]aresample=48000,alimiter=limit=0.95[voicekey]')
        filters.append('[native][voicekey]amix=inputs=2:duration=longest:normalize=0[key]')
        key='[key]'
    else:key='[native]'
    filters.append(f'[bgm]{key}sidechaincompress=threshold=0.025:ratio=6:attack=35:release=500:makeup=1[duck]')
    ducked=stems/'bgm_ducked.wav'
    # Export the ducked BGM stem separately for editability/QC.
    duck_graph=';'.join(filters[:-1]+[filters[-1]])
    duck_cmd=cmd.copy()+['-filter_complex',duck_graph,'-map','[duck]','-ar',str(SR),'-ac','2','-t',str(duration),str(ducked)]
    _run(duck_cmd)
    if voice_path:
        mix_inputs=[ducked,native,audio/'sfx.wav',audio/'ambient.wav',voice_path]
        mix_cmd=[_ffmpeg(),'-y']
        for inp in mix_inputs:mix_cmd+=['-i',str(inp)]
        mix_filter='[0:a][1:a][2:a][3:a][4:a]amix=inputs=5:duration=longest:normalize=0,atrim=duration='+str(duration)+',alimiter=limit=0.95[pre]'
    else:
        mix_inputs=[ducked,native,audio/'sfx.wav',audio/'ambient.wav']
        mix_cmd=[_ffmpeg(),'-y']
        for inp in mix_inputs:mix_cmd+=['-i',str(inp)]
        mix_filter='[0:a][1:a][2:a][3:a]amix=inputs=4:duration=longest:normalize=0,atrim=duration='+str(duration)+',alimiter=limit=0.95[pre]'
    pre=stems/'premaster.wav'; mix_cmd+=['-filter_complex',mix_filter,'-map','[pre]','-ar',str(SR),'-ac','2','-t',str(duration),str(pre)]; _run(mix_cmd)
    target_lufs=float(project.get('format',{}).get('loudness_lufs',-14)); target_tp=float(project.get('format',{}).get('true_peak_dbtp',-1.3))
    common=[_ffmpeg(),'-hide_banner','-nostats','-i',str(pre),'-af',f'loudnorm=I={target_lufs}:TP={target_tp}:LRA=11:print_format=json','-f','null','-']
    log=_run(common); matches=list(re.finditer(r'\{\s*"input_i".*?\}',log,re.S))
    if not matches: raise RuntimeError('ffmpeg loudnorm first pass did not return measurements')
    stats=json.loads(matches[-1].group())
    af=f'loudnorm=I={target_lufs}:TP={target_tp}:LRA=11:linear=true:print_format=summary'
    af+=f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:offset={stats['target_offset']}"
    final=audio/'mix.wav'; reportlog=_run([_ffmpeg(),'-y','-i',str(pre),'-af',af,'-ar',str(SR),'-ac','2',str(final)])
    orig=_block_rms(audio/'bgm.wav'); duck=_block_rms(ducked); key_rms=_block_rms(native)
    if voice_path:
        vr=_block_rms(voice_path); m=min(len(key_rms),len(vr)); key_rms=np.sqrt(key_rms[:m]**2+vr[:m]**2)
    m=min(len(orig),len(duck),len(key_rms)); active=key_rms[:m]>.012
    reductions=20*np.log10(np.maximum(duck[:m],1e-8)/np.maximum(orig[:m],1e-8))
    observed=reductions[active]
    duck_report={'key_active_threshold_rms':.012,'active_windows':int(np.count_nonzero(active)),'window_seconds':.1,'mean_attenuation_db':round(float(np.mean(observed)),2) if len(observed) else None,'min_attenuation_db':round(float(np.min(observed)),2) if len(observed) else None,'max_attenuation_db':round(float(np.max(observed)),2) if len(observed) else None,'measured_from':'native/optional voice and original vs exported ducked BGM PCM stems'}
    report={'duration_seconds':duration,'sample_rate':SR,'target_loudness_lufs':target_lufs,'target_true_peak_dbtp':target_tp,'loudnorm_first_pass':stats,'final_measurements_text':reportlog[-1800:],'output_metrics':_loudness_metrics(final),'native_sources':native_entries,'native_audio_preserved':True,'voice_stem':str(voice_path) if voice_path else None,'voice_handling':'optional supplied stem mixed as-is; no voice cloning or identity similarity claims','stems':{'diegetic':'audio/stems/diegetic.wav','bgm':'audio/bgm.wav','bgm_ducked':'audio/stems/bgm_ducked.wav','sfx':'audio/sfx.wav','ambient':'audio/ambient.wav','premaster':'audio/stems/premaster.wav'},'ducking':duck_report,'method':'ffmpeg EBU R128 two-pass loudnorm'}
    (audio/'mix_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"Mixed {duration:.3f}s -> {final}; RMS {report['output_metrics']['rms_dbfs']} dBFS, peak {report['output_metrics']['sample_peak_dbfs']} dBFS")


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--project',default='white-gloves-v2'); p.add_argument('--voice',help='optional supplied voice stem (never synthesized or cloned)'); sub=p.add_subparsers(dest='command',required=True); sub.add_parser('prepare'); sub.add_parser('mix'); a=p.parse_args(argv)
    project_path=_project_path(a.project)
    if not project_path.exists(): p.error(f'project file does not exist: {project_path}')
    if a.command=='prepare':prepare(project_path)
    else:mix(project_path,a.voice)
    return 0
if __name__=='__main__': raise SystemExit(main())




