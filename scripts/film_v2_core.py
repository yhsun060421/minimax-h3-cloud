#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reproducible V2 horror-trailer stages. No legacy project mutation or title rendering."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FFMPEG=ROOT/'tools/ffmpeg/bin/ffmpeg.exe'
FFPROBE=ROOT/'tools/ffmpeg/bin/ffprobe.exe'
NODE=shutil.which('node') or 'node'
H3=ROOT/'vendor/MiniMax-H3-Cloud/plugins/minimax-h3-cloud/runtime/scripts/h3-cloud.mjs'
H3CFG=ROOT/'config/minimax-h3-cloud/config.json'
NO_TEXT='no on-screen text, no captions, no subtitles, no logos, no watermarks, no overlay graphics.'
NO_MUSIC='non_diegetic_music: N/A - absolutely no background music or score; diegetic sound only.'

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def atomic_json(path,obj):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=path.name+'.',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(obj,f,ensure_ascii=False,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def load_project(value):
    p=Path(value)
    if p.is_file(): path=p.resolve()
    else: path=(ROOT/'data/film-projects'/str(value)/'project.json').resolve()
    if not path.is_file(): raise FileNotFoundError(f'project not found: {path}')
    data=json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema_version') not in (2,'2','v2') and data.get('version') not in (2,3,'2','3','v2','v3'):
        raise ValueError('refusing unsupported project schema; expected schema_version=2')
    return path,data

def items(p): return p.get('segments',p.get('shots',[]))
def relpath(base,s):
    q=Path(s); return (q if q.is_absolute() else base/q).resolve()
def is_forbidden_media(raw):
    s=str(raw).replace('\\','/')
    parts=[x for x in s.split('/') if x not in ('','.')]
    if '..' in parts: return True
    low=s.lower()
    return '/data/film-projects/' in low or low.startswith('data/film-projects/')
def validate_project(p,base):
    errors=[]
    if p.get('fps')!=24: errors.append('fps must be 24')
    target=float(p.get('target_duration',p.get('target_duration_seconds',0)))
    segs=items(p)
    if not segs: errors.append('segments/shots must be non-empty')
    ids=set()
    for s in segs:
        sid=s.get('id')
        if not sid or sid in ids: errors.append(f'missing/duplicate segment id: {sid}')
        ids.add(sid)
        d=float(s.get('duration',0))
        if not 2<=d<=15: errors.append(f'{sid}: duration must be 2..15 seconds')
        prompt=str(s.get('prompt',''))
        for field in ('integrated_multimodal_description:', 'overall_soundscape:', 'non_diegetic_music:'):
            if prompt.count(field)!=1: errors.append(f'{sid}: prompt must contain exactly one {field} field')
        if 'non_diegetic_music:' in prompt and 'N/A' not in prompt.split('non_diegetic_music:',1)[1]: errors.append(f'{sid}: non_diegetic_music must be N/A')
        if not all(x in prompt.lower() for x in ('no on-screen text','no subtitles','no logos','no watermarks')): errors.append(f'{sid}: prompt must prohibit text/subtitles/logos/watermarks')
        cams=s.get('shots',[])
        if not cams: errors.append(f'{sid}: explicit shots camera/transitions required')
        cursor=0.0
        for i,c in enumerate(cams):
            try: start=float(c['start']); end=float(c['end'])
            except (KeyError,TypeError,ValueError):
                errors.append(f'{sid} shot {i+1}: numeric start/end required'); continue
            if abs(start-cursor)>1e-6: errors.append(f'{sid} shot {i+1}: intervals must be contiguous; expected start {cursor:g}, got {start:g}')
            if end<=start: errors.append(f'{sid} shot {i+1}: end must be greater than start')
            cursor=end
            if not c.get('camera') or not c.get('transition_out') or not c.get('action') or not c.get('framing'):
                errors.append(f'{sid} shot {i+1}: framing/action/camera/transition_out required')
        if cams and abs(cursor-d)>1e-6: errors.append(f'{sid}: shot intervals end at {cursor:g}s, segment duration is {d:g}s')
        for key in ('video','path','output','prompt_file'):
            if s.get(key) and is_forbidden_media(s[key]): errors.append(f'{sid}: unsafe media path forbidden: {key}')
        for which,path_value in (s.get('keyframes') or {}).items():
            kp=relpath(base,path_value)
            if is_forbidden_media(path_value): errors.append(f'{sid}: unsafe keyframe path forbidden: {which}')
            if kp.is_file():
                try:
                    from PIL import Image
                    with Image.open(kp) as im:
                        expected=p.get('image',{}).get('size','4096x2304')
                        ew,eh=(int(v) for v in expected.lower().split('x',1))
                        if im.size!=(ew,eh): errors.append(f'{sid} {which} keyframe dimensions {im.width}x{im.height}, expected {ew}x{eh}')
                except Exception as e: errors.append(f'{sid} {which} keyframe unreadable: {e}')
    bridges=p.get('bridges',[])
    if len(bridges)!=max(0,len(segs)-1): errors.append('bridges must contain exactly one bridge between adjacent segments')
    for i,b in enumerate(bridges):
        d=float(b.get('duration',2)); generated=float(b.get('generated_duration',d))
        if not 2<=d<=5: errors.append(f"{b.get('id',i)}: bridge duration must be 2..5 seconds")
        if not d<=generated<=5: errors.append(f"{b.get('id',i)}: generated_duration must be between planned duration and 5 seconds")
        if i<len(segs) and b.get('from')!=segs[i]['id']: errors.append(f'bridge {i}: from dependency must be {segs[i]["id"]}')
        if i+1<len(segs) and b.get('to')!=segs[i+1]['id']: errors.append(f'bridge {i}: to dependency must be {segs[i+1]["id"]}')
        for key in ('video','first_frame','last_frame','prompt_file'):
            if b.get(key) and is_forbidden_media(b[key]): errors.append(f'{b.get("id",i)}: unsafe media path forbidden: {key}')
        if not b.get('prompt'): errors.append(f'{b.get("id",i)}: bridge prompt required')
    # Check all path-valued media references recursively, including timeline and keyframe declarations.
    def scan(node,where='project'):
        if isinstance(node,dict):
            for k,v in node.items():
                if isinstance(v,str) and (is_forbidden_media(v) or k.lower() in {'video','path','output','source','first_frame','last_frame','image','prompt_file','refs'} or k.lower().endswith('_path')):
                    if is_forbidden_media(v): errors.append(f'{where}.{k}: unsafe media reference forbidden')
                else: scan(v,f'{where}.{k}')
        elif isinstance(node,list):
            for i,v in enumerate(node): scan(v,f'{where}[{i}]')
    scan(p)
    for ref_name,ref_path in (p.get('refs') or {}).items():
        if is_forbidden_media(ref_path): errors.append(f'project.refs.{ref_name}: unsafe media reference forbidden')
    planned=sum(round(float(s.get('duration',0))*24) for s in segs)+sum(round(float(b.get('duration',2))*24) for b in bridges)
    if target and planned!=round(target*24): errors.append(f'planned timeline {planned} frames ({planned/24:g}s) does not equal target {target:g}s')
    return errors

def dep_manifest(path):
    return {'path':str(path.resolve()),'sha256':sha(path),'bytes':path.stat().st_size}
def read_manifest(path):
    try:return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):return {}
def valid_cached(entry,deps,out):
    return bool(entry and out.is_file() and entry.get('dependencies')==deps and entry.get('output',{}).get('sha256')==sha(out) and entry['output'].get('bytes')==out.stat().st_size)
def keyframes(args,path,p):
    from hualong_image import generate_image,load_cfg
    base=path.parent; outdir=base/'keyframes'; outdir.mkdir(parents=True,exist_ok=True); mf=outdir/'manifest.json'; manifest=read_manifest(mf); manifest=manifest if isinstance(manifest,dict) else {}
    refsmap={k:relpath(ROOT,v) for k,v in p.get('refs',{}).items()}; tasks=[]; only=set(args.only.split(',')) if args.only else None
    im=p.get('image',{}); model=im.get('model','gpt-image-2.6-free'); size=im.get('size','4096x2304')
    for s in items(p):
        sid=s['id']
        if only and sid not in only: continue
        for typ,pk,rk in [('first','start_prompt','start'),('last','end_prompt','end')]:
            prompt=(s.get(pk) or '').strip()
            if not prompt: continue
            refs=[refsmap[k] for k in (s.get('refs',{}).get(rk,[]) or []) if k in refsmap]
            if any(not x.is_file() for x in refs): raise FileNotFoundError('missing keyframe reference')
            deps={'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'refs':[dep_manifest(x) for x in refs],'model':model,'size':size}
            out=outdir/f'{sid}_{typ}.png'; ent=manifest.get(f'{sid}:{typ}')
            if args.resume and valid_cached(ent,deps,out) and out.stat().st_size>10000:
                try:
                    from PIL import Image
                    with Image.open(out) as im: actual_size=im.size
                    expected_size=tuple(int(v) for v in size.lower().split('x',1))
                    if actual_size==expected_size and ent.get('dimensions')=={'width':actual_size[0],'height':actual_size[1]}: continue
                except Exception: pass
            tasks.append((sid,typ,prompt,refs,out,deps))
    if args.dry_run: print(f'keyframe tasks={len(tasks)} workers={args.workers}'); return 0
    cfg=load_cfg()
    def run(t):
        sid,typ,prompt,refs,out,deps=t; result=generate_image(prompt=prompt,output=str(out),model=model,size=size,refs=[str(x) for x in refs],cfg=cfg)
        if not out.is_file() or out.stat().st_size<10000: raise RuntimeError('generated image failed size check')
        from PIL import Image
        with Image.open(out) as image: dimensions={'width':image.width,'height':image.height}
        return f'{sid}:{typ}',{'dependencies':deps,'output':dep_manifest(out),'dimensions':dimensions,'result':{k:v for k,v in result.items() if k!='api_key'}}
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures=[ex.submit(run,t) for t in tasks]
        for f in as_completed(futures):
            k,v=f.result(); manifest[k]=v; atomic_json(mf,manifest)
    return 0

def prompt_for(item,duration,bridge=False):
    if bridge: return f"integrated_multimodal_description: Cinematic horror transition, 24fps, {duration:g} seconds. A seamless atmospheric bridge using the actual supplied first and last frames; deliberate restrained camera movement and motivated transition. {item.get('prompt','')} {NO_TEXT}\noverall_soundscape: Diegetic transition ambience only.\n{NO_MUSIC}"
    return item['prompt']
def h3_env():
    sys.path.insert(0,str(ROOT/'scripts'))
    import film_pipeline
    return film_pipeline.h3_env()
def _stop_h3(env,log_handle=None):
    cmd=[str(NODE),str(H3),'stop','--yes','--config',str(H3CFG)]
    try:
        subprocess.run(cmd,cwd=ROOT,env=env,stdout=log_handle or subprocess.DEVNULL,stderr=subprocess.STDOUT,timeout=180,check=False)
    except Exception:
        pass

def invoke_h3(prompt,outdir,duration,megapixels,first,last,log_path=None,aspect_ratio='16:9'):
    keep_running=os.environ.get('H3_KEEP_RUNNING','1') not in ('0','false','False')
    outdir.mkdir(parents=True,exist_ok=True)
    env=h3_env(); log_path=Path(log_path or (outdir/'h3.log')); log_path.parent.mkdir(parents=True,exist_ok=True)
    started=__import__('time').monotonic(); retry_window=7200; retry_delay=30; attempt=0; env=h3_env()
    while True:
        attempt+=1
        attempt_dir=outdir/f'_attempt_{attempt:03d}_{__import__("uuid").uuid4().hex}'
        attempt_dir.mkdir(parents=True,exist_ok=False)
        pf=attempt_dir/'prompt.txt'; pf.write_text(prompt,encoding='utf-8')
        cmd=[str(NODE),str(H3),'generate','--config',str(H3CFG),'--aspect-ratio',str(aspect_ratio),'--duration-seconds',str(duration),'--megapixels',str(megapixels),'--prompt-file',str(pf),'--output-dir',str(attempt_dir),'--yes']
        if keep_running: cmd.append('--keep-running')
        if first: cmd += ['--first-frame-image',str(first)]
        if last: cmd += ['--last-frame-image',str(last)]
        with log_path.open('a',encoding='utf-8') as log:
            log.write(f'\n[{__import__("datetime").datetime.now().isoformat()}] attempt {attempt}: starting cloud job\n'); log.flush()
            try: proc=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            except Exception:
                if not keep_running: _stop_h3(env,log)
                raise
            try: rc=proc.wait(timeout=1800)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait(); log.write('H3 command timed out after 1800 seconds\n'); rc=124
            log.flush()
            artifacts=sorted(attempt_dir.rglob('*.mp4'),key=lambda f:f.stat().st_mtime,reverse=True)
            # Only inspect this unique invocation directory; a valid tiny artifact still means the paid job succeeded.
            for artifact in artifacts:
                try:
                    decoded_frames,_=probe_frames(artifact)
                    if decoded_frames>0: return artifact
                except Exception: continue
            if rc==0:
                if not keep_running: _stop_h3(env)
                raise RuntimeError(f'H3 returned success but no valid mp4; inspect {log_path}')
            log.flush()
        text=log_path.read_text(encoding='utf-8',errors='replace')
        marker=f'attempt {attempt}: starting cloud job'
        text=text.rsplit(marker,1)[-1].lower()
        resource_error=('226604' in text or 'outofresources' in text or 'out of resources' in text)
        # 库存不足与云端临时传输/实例启动失败都属于可重试的瞬时错误；
        # 仅把明显确定性的配置/鉴权/参数错误排除在重试窗口外。
        transient_error = resource_error or any(k in text for k in (
            'compshare_process_error', 'runtime transport', 'ssh', 'connect-timeout',
            'timed out', 'timeout', 'connection reset', 'econn', 'socket hang up'))
        deterministic_error = any(k in text for k in (
            'invalid api key', 'unauthorized', 'authentication', 'permission denied',
            'prompt file not found', 'unknown option', 'invalid option'))
        elapsed=__import__('time').monotonic()-started
        if (deterministic_error or not transient_error) or elapsed+retry_delay>retry_window:
            with log_path.open('a',encoding='utf-8') as log: log.write(f'retry stopped rc={rc}, resource_error={resource_error}, transient_error={transient_error}, elapsed={elapsed:.1f}s\n')
            if not keep_running: _stop_h3(env)
            raise RuntimeError(f'H3 failed (rc={rc}); inspect {log_path}')
        with log_path.open('a',encoding='utf-8') as log:
            delay=6 if resource_error else retry_delay
            log.write(f'transient failure rc={rc}; no successful mp4 artifact; keep_running={keep_running}; retry in {delay}s (max {retry_window}s total)\n')
            if not keep_running: _stop_h3(env,log)
        __import__('time').sleep(delay)
    

def gen_stage(args,path,p,bridge=False):
    base=path.parent; kind='bridges' if bridge else 'clips'; folder=base/kind; folder.mkdir(parents=True,exist_ok=True); mf=folder/'manifest.json'; manifest=read_manifest(mf); manifest=manifest if isinstance(manifest,dict) else {}
    seq=p.get('bridges',[]) if bridge else items(p); only=set(args.only.split(',')) if args.only else None; tasks=[]
    if args.dry_run:
        selected=[x for i,x in enumerate(seq) if not only or x.get('id',f'b{i+1:02d}' if bridge else '') in only]
        print(f'{kind} tasks={len(selected)} workers={args.workers}; dry run: no local writes or cloud calls'); return 0
    for i,x in enumerate(seq):
        sid=x.get('id',f'b{i+1:02d}' if bridge else '')
        if only and sid not in only: continue
        duration=float(x.get('generated_duration',2.084) if bridge else x.get('duration',0)); outdir=folder/sid
        if bridge:
            if i+1>=len(items(p)): continue
            a,b=items(p)[i],items(p)[i+1]
            va_raw=relpath(base,a.get('video',f'clips/{a["id"]}/video.mp4')); vb_raw=relpath(base,b.get('video',f'clips/{b["id"]}/video.mp4'))
            if not va_raw.is_file() or not vb_raw.is_file(): raise FileNotFoundError(f'bridge source videos missing for {sid}')
            va=normalize_shot(va_raw,base,a,p['fps']); vb=normalize_shot(vb_raw,base,b,p['fps'])
            boundaries=base/'frames/boundaries'; boundaries.mkdir(parents=True,exist_ok=True)
            fa=boundaries/f'{a["id"]}_last.png'; fb=boundaries/f'{b["id"]}_first.png'
            extract_boundary(va,fa,'last'); extract_boundary(vb,fb,'first')
            submitted_prompt=prompt_for(x,duration,True)
            deps={'from_video':dep_manifest(va),'to_video':dep_manifest(vb),'from_frame':dep_manifest(fa),'to_frame':dep_manifest(fb),'prompt_sha256':hashlib.sha256(submitted_prompt.encode()).hexdigest(),'duration':duration,'generated_duration':float(x.get('generated_duration',duration)),'planned_duration':float(x.get('duration',duration)),'trim_frames':x.get('trim_frames',{'head':1,'tail':1}),'fps':int(p['fps']),'aspect_ratio':p.get('video',{}).get('aspect_ratio','16:9'),'megapixels':p.get('video',{}).get('megapixels',0.98)}
            first,last=fa,fb
        else:
            first=base/'keyframes'/f'{sid}_first.png'; last=base/'keyframes'/f'{sid}_last.png'
            if not first.is_file() or not last.is_file(): raise FileNotFoundError(f'keyframes missing for {sid}')
            submitted_prompt=prompt_for(x,duration,False)
            deps={'first':dep_manifest(first),'last':dep_manifest(last),'prompt_sha256':hashlib.sha256(submitted_prompt.encode()).hexdigest(),'duration':duration,'fps':int(p['fps']),'aspect_ratio':p.get('video',{}).get('aspect_ratio','16:9'),'megapixels':(p.get('video',{}).get('high_duration_megapixels',0.8) if duration>13 else p.get('video',{}).get('megapixels',0.98))}
        out=outdir/'video.mp4'; ent=manifest.get(sid)
        if args.resume and valid_cached(ent,deps,out): continue
        mp=0.8 if duration>13 else 0.98
        tasks.append((sid,x,duration,outdir,out,first,last,deps,mp))
    if args.dry_run: print(f'{kind} tasks={len(tasks)} workers={args.workers}; cloud jobs auto-stop individually'); return 0
    if args.workers!=1: raise ValueError('H3 uses one shared cloud GPU; shots/bridges require --workers 1')
    logdir=base/'logs'; logdir.mkdir(parents=True,exist_ok=True)
    for t in tasks:
        sid,x,duration,outdir,out,first,last,deps,mp=t
        # invoke_h3 creates a unique output directory per paid attempt.
        got=invoke_h3(prompt_for(x,duration,bridge),outdir,duration,mp,first,last,logdir/f'{sid}.h3.log',aspect_ratio=p.get('video',{}).get('aspect_ratio','16:9'))
        out.parent.mkdir(parents=True,exist_ok=True); os.replace(got,out)
        entry={'dependencies':deps,'output':dep_manifest(out),'source_path':str(out.resolve()),'duration_requested':duration,'megapixels':mp}
        try:
            from PIL import Image
            with Image.open(first) as im: entry['first_frame_dimensions']={'width':im.width,'height':im.height}
            with Image.open(last) as im: entry['last_frame_dimensions']={'width':im.width,'height':im.height}
        except Exception: pass
        manifest[sid]=entry; atomic_json(mf,manifest)
    return 0

def probe_frames(video):
    r=subprocess.run([str(FFPROBE),'-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=nb_read_frames,r_frame_rate','-of','json',str(video)],capture_output=True,text=True,check=True)
    st=json.loads(r.stdout)['streams'][0]; return int(st.get('nb_read_frames') or 0),st.get('r_frame_rate')
def _rate_value(rate):
    from fractions import Fraction
    value=float(Fraction(str(rate))) if rate and rate!='0/0' else 24.0
    if value<=0: raise ValueError(f'invalid source frame rate: {rate}')
    return value

def normalize_shot(source,base,segment,fps=24):
    """Retiming-normalize a narrative clip once; every downstream endpoint uses this file."""
    source=Path(source).resolve()
    if not source.is_file(): raise FileNotFoundError(source)
    target_frames=round(float(segment['duration'])*fps)
    count,rate=probe_frames(source)
    if count<1: raise ValueError(f'no decoded shot frames: {source}')
    source_fps=_rate_value(rate)
    source_span=(count-1)/source_fps if count>1 else 0
    target_span=(target_frames-1)/fps if target_frames>1 else 0
    ratio=(target_span/source_span) if source_span else 1.0
    if not 0.5<=ratio<=2.0: raise ValueError(f'large retiming ratio {ratio:.5f} for {segment["id"]}; refusing to distort performance')
    out=source.parent/'normalized.mkv'; temp=source.parent/'normalized.part.mkv'
    manifest_path=Path(base)/'clips'/'normalized_manifest.json'
    manifest=read_manifest(manifest_path); manifest=manifest if isinstance(manifest,dict) else {}
    deps={'source':dep_manifest(source),'target_frames':target_frames,'fps':fps,'source_frames':count,'source_rate':rate,'retime_ratio':round(ratio,12)}
    entry=manifest.get(segment['id'])
    if valid_cached(entry,deps,out):
        actual,actual_rate=probe_frames(out)
        if actual==target_frames and _rate_value(actual_rate)==float(fps): return out
    temp.unlink(missing_ok=True)
    filters=f"setpts=(PTS-STARTPTS)*{ratio:.12f},fps={fps},trim=end_frame={target_frames},setpts=PTS-STARTPTS"
    audio_probe=subprocess.run([str(FFPROBE),'-v','error','-select_streams','a:0','-show_entries','stream=index','-of','csv=p=0',str(source)],capture_output=True,text=True,check=True)
    cmd=[str(FFMPEG),'-y','-i',str(source),'-map','0:v:0','-vf',filters,'-frames:v',str(target_frames)]
    if audio_probe.stdout.strip():
        atempo=1.0/ratio
        cmd += ['-map','0:a:0','-af',f'atempo={atempo:.12f},aresample=48000,apad,atrim=end={target_frames/fps:.9f}','-c:a','pcm_s16le']
    else: cmd += ['-an']
    cmd += ['-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-r',str(fps),str(temp)]
    try: subprocess.run(cmd,check=True,capture_output=True,text=True)
    except subprocess.CalledProcessError as exc: raise RuntimeError(f'shot normalization failed for {segment["id"]}: {exc.stderr[-2000:]}') from exc
    actual,actual_rate=probe_frames(temp)
    if actual!=target_frames:
        temp.unlink(missing_ok=True); raise RuntimeError(f'normalized {segment["id"]} has {actual} frames; expected {target_frames}')
    os.replace(temp,out)
    manifest[segment['id']]={'dependencies':deps,'output':dep_manifest(out),'frames':actual,'fps':actual_rate,'retime_ratio':round(ratio,12),'full_source_range_preserved':True,'audio_retimed_with_video':bool(audio_probe.stdout.strip())}
    atomic_json(manifest_path,manifest)
    return out

def extract_boundary(video,out,which):
    count,_=probe_frames(video)
    if count<1: raise ValueError(f'no decoded frames in {video}')
    idx=0 if which=='first' else count-1
    subprocess.run([str(FFMPEG),'-y','-i',str(video),'-vf',f'select=eq(n\\,{idx})','-fps_mode','passthrough','-frames:v','1',str(out)],capture_output=True,check=True)
    if not out.is_file(): raise RuntimeError(f'boundary extraction failed: {out}')
    atomic_json(out.with_suffix('.json'),{'source':str(video.resolve()),'source_sha256':sha(video),'frame_index':idx,'decoded_frame_count':count,'output_sha256':sha(out)})
def boundaries(args,path,p):
    base=path.parent; d=base/'frames/boundaries'; d.mkdir(parents=True,exist_ok=True)
    if args.dry_run: print(f'boundary jobs={len(items(p))*2}'); return 0
    for s in items(p):
        v=relpath(base,s.get('video',f'clips/{s["id"]}/video.mp4'))
        if not v.is_file(): raise FileNotFoundError(v)
        v=normalize_shot(v,base,s,p['fps'])
        for typ in ('first','last'):
            out=d/f'{s["id"]}_{typ}.png'; meta=read_manifest(out.with_suffix('.json'))
            if args.resume and meta.get('source_sha256')==sha(v) and out.is_file() and meta.get('output_sha256')==sha(out): continue
            extract_boundary(v,out,typ)
    return 0

def assemble(args,path,p):
    base=path.parent; segs=items(p); bridges=p.get('bridges',[]); units=[]
    for i,s in enumerate(segs):
        units.append({'id':s['id'],'kind':'shot','source':str(relpath(base,s.get('video',f'clips/{s["id"]}/video.mp4')).parent/'normalized.mkv'),'original_source':str(relpath(base,s.get('video',f'clips/{s["id"]}/video.mp4'))),'planned_frames':round(float(s['duration'])*24),'head_frames':0,'tail_frames':0})
        if i<len(bridges):
            b=bridges[i]; bid=b.get('id',f'b{i+1:02d}'); dur=float(b.get('generated_duration',2.084)); trims=b.get('trim_frames',{'head':1,'tail':1})
            units.append({'id':bid,'kind':'bridge','source':str(relpath(base,b.get('video',f'bridges/{bid}/video.mp4'))),'planned_frames':round(float(b.get('duration',2))*24),'head_frames':int(trims.get('head',1)),'tail_frames':int(trims.get('tail',1)),'generated_duration':dur})
    planned=sum(u['planned_frames'] for u in units)
    if args.dry_run: print(f'assemble units={len(units)} frames={planned} duration={planned/24:.3f}s; dry run: no local writes or cloud calls'); return 0
    for u in units:
        required=u.get('original_source') if u['kind']=='shot' else u['source']
        if not Path(required).is_file(): raise FileNotFoundError(required)
    for u in units:
        if u['kind']=='shot':
            seg=next(x for x in segs if x['id']==u['id'])
            u['source']=str(normalize_shot(Path(u['original_source']),base,seg,p['fps']))
    work=ROOT/'tmp/film-v2-assemble'/base.name; work.mkdir(parents=True,exist_ok=True); normalized=[]; audios=[]
    for ix,u in enumerate(units):
        src=Path(u['source']); frames=u['planned_frames']; source_frames,_=probe_frames(src)
        usable=max(0,source_frames-u['head_frames']-u['tail_frames'])
        u['source_decoded_frames']=source_frames
        u['source_usable_frames_after_boundary_trim']=usable
        u['end_padding_clone_frames']=max(0,frames-usable)
        u['end_padding_note']='clones final usable frame(s) at unit end when source is shorter than planned; inspect for frozen tail' if u['end_padding_clone_frames'] else None
        fw=int(p.get('format',{}).get('width',3840)); fh=int(p.get('format',{}).get('height',2160)); vf=f"select='gte(n,{u['head_frames']})',setpts=PTS-STARTPTS,fps=24,trim=end_frame={usable},tpad=stop_mode=clone:stop_duration={frames/24:.8f},trim=end_frame={frames},scale={fw}:{fh}:force_original_aspect_ratio=increase,crop={fw}:{fh},setsar=1,format=yuv420p"
        vo=work/f'{ix:03d}.mp4'
        subprocess.run([str(FFMPEG),'-y','-i',str(src),'-vf',vf,'-frames:v',str(frames),'-an','-c:v','libx264','-preset','veryfast','-crf','18','-r','24',str(vo)],check=True)
        normalized.append(vo)
        ao=work/f'{ix:03d}.wav'
        # Preserve only diegetic source audio; explicitly synthesize silence where absent.
        probe=subprocess.run([str(FFPROBE),'-v','error','-select_streams','a:0','-show_entries','stream=index','-of','csv=p=0',str(src)],capture_output=True,text=True)
        if probe.stdout.strip():
            af=f"atrim=end={frames/24:.8f},asetpts=PTS-STARTPTS,apad=pad_dur={frames/24:.8f},atrim=end={frames/24:.8f},aresample=48000"
            subprocess.run([str(FFMPEG),'-y','-i',str(src),'-af',af,'-t',f'{frames/24:.8f}','-c:a','pcm_s16le',str(ao)],check=True)
        else: subprocess.run([str(FFMPEG),'-y','-f','lavfi','-i',f'anullsrc=r=48000:cl=stereo:d={frames/24:.8f}','-t',f'{frames/24:.8f}','-c:a','pcm_s16le',str(ao)],check=True)
        audios.append(ao)
    concat=work/'video.txt'; concat.write_text(''.join("file '"+x.as_posix().replace("'","'\\''")+"'\n" for x in normalized),encoding='utf-8')
    out=base/'output'; out.mkdir(parents=True,exist_ok=True)
    subprocess.run([str(FFMPEG),'-y','-f','concat','-safe','0','-i',str(concat),'-an','-c:v','copy','-movflags','+faststart',str(out/'base_picture.mp4')],check=True)
    ac=work/'audio.txt'; ac.write_text(''.join("file '"+x.as_posix().replace("'","'\\''")+"'\n" for x in audios),encoding='utf-8')
    subprocess.run([str(FFMPEG),'-y','-f','concat','-safe','0','-i',str(ac),'-c:a','pcm_s16le',str(out/'diegetic_audio.wav')],check=True)
    # Stable paths consumed by the audio-post pipeline; files are copied, never re-encoded.
    import shutil
    audio_dir=base/'audio'; (audio_dir/'stems').mkdir(parents=True,exist_ok=True)
    shutil.copy2(out/'diegetic_audio.wav',audio_dir/'diegetic.wav')
    shutil.copy2(out/'diegetic_audio.wav',audio_dir/'stems/diegetic.wav')
    # Frame-indexed manifest is source of truth for all later compositing.
    cursor=0
    for u in units:
        u['start_frame']=cursor; u['end_frame_exclusive']=cursor+u['planned_frames']; u['source_sha256']=sha(u['source'])
        if u.get('original_source'): u['original_source_sha256']=sha(u['original_source'])
        cursor+=u['planned_frames']
    timeline={'fps':24,'total_frames':planned,'duration_seconds':planned/24,'units':units,'title_overlay':{'text':p.get('title',''),'start_frame':round(max(0,(planned/24)-5)*24),'end_frame':planned,'source':'overlay track only; not rendered here'}}
    atomic_json(base/'timeline.json',timeline)
    return 0

def qc(args,path,p):
    base=path.parent; errors=validate_project(p,base); pending=['visual_no_text_manual_review','audio_listening_manual_review','voice_identity_manual_review','overlay_text_manual_review']; report={'project':str(path),'structural_checks':{'project_valid':not errors,'errors':errors},'manual_review':{x:'pending' for x in pending}}
    tl=read_manifest(base/'timeline.json')
    if tl:
        report['timeline']={'fps':tl.get('fps'),'total_frames':tl.get('total_frames'),'duration_seconds':tl.get('duration_seconds'),'units':len(tl.get('units',[]))}
        pic=base/'output/base_picture.mp4'
        if pic.exists():
            n,fps=probe_frames(pic); report['base_picture']={'path':str(pic),'sha256':sha(pic),'decoded_frames':n,'fps':fps,'matches_timeline':n==tl.get('total_frames')}
            if n!=tl.get('total_frames'): errors.append('base picture frame count mismatch')
    report['structural_checks']['errors']=errors; report['structural_checks']['passed']=not errors
    atomic_json(base/'output/qc_report.json',report); print(json.dumps(report,ensure_ascii=False,indent=2)); return 0 if not errors else 1

def main(argv=None):
    ap=argparse.ArgumentParser(description='V2 film production core')
    ap.add_argument('--project',required=True,help='V2 project ID or project.json path')
    ap.add_argument('action',choices=['validate','keyframes','shots','boundaries','bridges','assemble-picture','qc'])
    ap.add_argument('--workers',type=int,default=None); ap.add_argument('--only'); ap.add_argument('--resume',action='store_true'); ap.add_argument('--dry-run',action='store_true')
    a=ap.parse_args(argv)
    if a.workers is None: a.workers=3 if a.action=='keyframes' else 1
    if a.workers<1: ap.error('--workers must be >=1')
    if a.action in ('shots','bridges') and a.workers!=1: ap.error('cloud video generation requires --workers 1 because the GPU is shared')
    path,p=load_project(a.project)
    if a.action=='validate':
        e=validate_project(p,path.parent); print(json.dumps({'valid':not e,'errors':e},ensure_ascii=False,indent=2)); return 0 if not e else 1
    if a.action=='keyframes': return keyframes(a,path,p)
    if a.action=='shots': return gen_stage(a,path,p)
    if a.action=='boundaries': return boundaries(a,path,p)
    if a.action=='bridges': return gen_stage(a,path,p,True)
    if a.action=='assemble-picture': return assemble(a,path,p)
    return qc(a,path,p)
if __name__=='__main__': raise SystemExit(main())

