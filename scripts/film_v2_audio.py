#!/usr/bin/env python3
"""Deterministic offline score and audio post for generic video projects.

制作音效前必须先用 sound skill（`scripts/sound_skill.py` + `.claude/skills/sound/`）
在 Freesound 检索/下载 CC0 真实素材；本脚本用于原创 BGM、合成兜底与混音。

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
    rng=np.random.default_rng(seed); n=round(duration*SR); mix=np.zeros((n,2),np.float32)
    # Slow, uneasy dissonant bowed cluster grows into abrasive high-register tremolo.
    for sec in sections:
        a,b,I=sec['start'],sec['end'],max(0,sec['intensity']); length=b-a
        if sec['name'].lower()=='drop': continue
        # progression in tritone/minor-second clusters, never a repeating loop
        notes=[36,37,43,48,49,55,60,61,67,72,73]
        step=1.0 if I<.55 else .5
        times=np.arange(a,b,step)
        for k,t in enumerate(times):
            note=notes[(k*3+int(a*2))%len(notes)] + (12 if I>.72 and k%3==1 else 0)
            dur=min(2.7,b-t+.25)
            amp=(.065+.18*I)*(0.74+0.26*math.sin(k*2.13))
            y=_tone(440*2**((note-69)/12),dur,rng,(1,.53,.29,.14),vibrato=.009+I*.035,detune=rng.uniform(-.8,.8))
            if I>.55:
                # bow scrape and tremolo, filtered noise keeps it organic and threatening
                noise=rng.standard_normal(len(y)).astype(np.float32)
                sos=signal.butter(3,[900,7000],btype='bandpass',fs=SR,output='sos')
                y += signal.sosfilt(sos,noise)*(.035*I)*_env(len(y),.08,.25)
                y *= (0.68+0.32*np.sin(2*np.pi*(5.5+I*7)*np.arange(len(y))/SR)**2)
            _place(mix,y,t,amp,pan=(-.55 if k%2 else .5))
    # Ominous sub drone, deliberately evolving pitch rather than a stationary sine.
    t=np.arange(n,dtype=np.float32)/SR
    section_gain=np.zeros(n,np.float32)
    for s in sections:
        lo=int(s['start']*SR); hi=min(n,int(s['end']*SR)); section_gain[lo:hi]=float(s['intensity'])
    # Suspense drop is near silence, retaining only a faint breath of room.
    phase=2*np.pi*(37*t + .8*np.sin(2*np.pi*.023*t))
    sub=(np.sin(phase)+.28*np.sin(phase*1.48))*(.045+.11*section_gain)
    _place(mix,sub.astype(np.float32),0,1,0)
    # Beat-locked low impacts/ostinato, 120 BPM; every second beat strengthens.
    for beat in np.arange(0,duration,.5):
        sec=next((s for s in sections if s['start']<=beat<s['end']),None)
        if not sec or sec['name'].lower()=='drop': continue
        I=max(0,sec['intensity']); strength=(.20+.48*I)*(1 if round(beat*2)%2==0 else .52)
        m=int(.34*SR); tt=np.arange(m,dtype=np.float32)/SR
        f=48*np.exp(-tt*9)+29
        th=2*np.pi*np.cumsum(f)/SR
        hit=(np.sin(th)+.25*np.sin(th*1.51))*np.exp(-tt*12)
        _place(mix,hit.astype(np.float32),beat,strength,0)
        # ticking metallic percussion every half-second, with timbral variation
        if I>.25:
            length=int(.075*SR); q=np.arange(length,dtype=np.float32)/SR
            tick=(rng.standard_normal(length)*np.exp(-q*65)).astype(np.float32)
            tick=signal.sosfilt(signal.butter(2,[2400,9500],btype='bandpass',fs=SR,output='sos'),tick)
            _place(mix,tick,beat,.035+.075*I,(-.7 if round(beat*2)%2 else .7))
    # Reverse swells into 8-second phrase marks and section transitions.
    marks=sorted(set([s['start'] for s in sections[1:]]+[x for x in np.arange(8,duration,8)]))
    for at in marks:
        if at<.8 or at>=duration: continue
        length=int(min(1.15,at)*SR); q=np.arange(length,dtype=np.float32)/SR
        noise=rng.standard_normal(length).astype(np.float32)
        noise=signal.sosfilt(signal.butter(3,[300,6500],btype='bandpass',fs=SR,output='sos'),noise)
        ramp=(q/(q[-1]+1e-9))**2
        _place(mix,(noise*ramp).astype(np.float32),at-length/SR,.10,0)
    # Strong final climax/title hit.
    if duration>.3:
        L=int(.9*SR); q=np.arange(L,dtype=np.float32)/SR
        hit=(np.sin(2*np.pi*(58*np.exp(-q*5)+27)*q)*np.exp(-q*4)).astype(np.float32)
        _place(mix,hit,duration-.85,.8,0)
    # globally conservative headroom, gentle highpass rumble/DC and safety limiter
    mix=signal.sosfilt(signal.butter(2,24,btype='highpass',fs=SR,output='sos'),mix,axis=0).astype(np.float32)
    peak=np.max(np.abs(mix)); mix*=min(1.0,.93/(peak+1e-9))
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
      'synthesis':{'method':'original deterministic Python synthesis (NumPy/SciPy); no samples, external music, generative service or API','seed':seed,'recipe':'evolving dissonant bowed-string-like clusters, sub-bass ostinato, metallic ticks, filtered reverse swells, impacts; intentional suspense drop; final climax'},'sfx':entries,'ambient':'audio/ambient.wav'}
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
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--project',default='demo-project'); p.add_argument('--voice',help='optional supplied voice stem (never synthesized or cloned)'); sub=p.add_subparsers(dest='command',required=True); sub.add_parser('prepare'); sub.add_parser('mix'); a=p.parse_args(argv)
    project_path=_project_path(a.project)
    if not project_path.exists(): p.error(f'project file does not exist: {project_path}')
    if a.command=='prepare':prepare(project_path)
    else:mix(project_path,a.voice)
    return 0
if __name__=='__main__': raise SystemExit(main())




