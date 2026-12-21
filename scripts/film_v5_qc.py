#!/usr/bin/env python3
"""《白手套》V5（HappyWan official · 720P 16:9）诚实、可复现的结构/媒体质检（不调用付费服务）。"""
from __future__ import annotations
import argparse, hashlib, json, math, re, shutil, subprocess, sys
from pathlib import Path
from typing import Any

ROOT=Path(__file__).resolve().parents[1]
FFBIN=ROOT/'tools/ffmpeg/bin'
FFPROBE=FFBIN/'ffprobe.exe'; FFMPEG=FFBIN/'ffmpeg.exe'
FPS=24
MANUAL_PENDING=['v5_script_detail_adherence_review','happywan_visual_quality_review','happywan_prompt_adherence_review','horror_score_listening_review','voice_consistency_manual_review','all_speech_subtitle_review','title_scale_review','kinetic_text_legibility_review','native_scene_adherence_review','phone_screen_off_review','heroine_black_shorts_reference_review','bridge_endpoint_semantic_review']

def sha(path:Path)->str:
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def bridge_frame_budget_ok(decoded:int,head:int,tail:int,planned:int,padding:int)->bool:
 usable=decoded-head-tail
 return usable>=0 and padding==max(0,planned-usable)
def final_manifest_status(final:Path, expected_inputs:dict[str,Path])->dict[str,Any]:
 sidecar=final.with_name(final.name+'.manifest.json')
 if not sidecar.is_file(): return {'present':False,'path':str(sidecar),'current':False,'errors':['final render manifest is missing']}
 try: data=json.loads(sidecar.read_text(encoding='utf-8'))
 except Exception as e: return {'present':True,'path':str(sidecar),'current':False,'errors':[f'final render manifest is unreadable: {e}']}
 errors=[]
 if data.get('schema')!='white-gloves-v2-final-v1': errors.append('final render manifest schema mismatch')
 output=data.get('output',{})
 if Path(output.get('path','')).resolve()!=final.resolve() or output.get('sha256')!=sha(final): errors.append('final output path/hash does not match manifest')
 inputs=data.get('inputs',{})
 for name,path in expected_inputs.items():
  row=inputs.get(name,{})
  if not path.is_file(): errors.append(f'current final input is missing: {name}')
  elif Path(row.get('path','')).resolve()!=path.resolve() or row.get('sha256')!=sha(path): errors.append(f'final render is stale for input: {name}')
 return {'present':True,'path':str(sidecar),'current':not errors,'errors':errors}
def run(cmd, timeout=180):
 return subprocess.run([str(x) for x in cmd],capture_output=True,text=True,timeout=timeout)
def probe(path:Path):
 r=run([FFPROBE,'-v','error','-show_streams','-show_format','-of','json',path])
 if r.returncode: raise RuntimeError(r.stderr.strip() or 'ffprobe failed')
 return json.loads(r.stdout)
def project_path(value:str)->Path:
 p=Path(value)
 if p.is_file(): return p.resolve()
 q=ROOT/'data/film-projects'/value/'project.json'
 if q.is_file(): return q.resolve()
 raise FileNotFoundError(q)
def resolve(base:Path,s):
 if not s:return None
 p=Path(str(s)); return (p if p.is_absolute() else base/p).resolve()
def check(condition,msg,errors):
 if not condition: errors.append(msg)
def stream_report(path, expected=None):
 data=probe(path); out={'path':str(path),'sha256':sha(path),'duration_seconds':float(data.get('format',{}).get('duration',0)),'streams':[]}
 for s in data.get('streams',[]):
  row={'codec_type':s.get('codec_type'),'codec_name':s.get('codec_name')}
  for k in ('width','height','r_frame_rate','avg_frame_rate','sample_rate','channels','pix_fmt','nb_frames','duration'): 
   if k in s: row[k]=s[k]
  out['streams'].append(row)
 return out

# Explicit endpoint tolerance: SSIM >= 0.80 AND normalized RGB RMSE <= 0.12.
# This is a coarse visual fidelity gate, not proof of semantic identity; metrics and thumbnails remain reviewable.
BRIDGE_SSIM_MIN=0.80
BRIDGE_RMSE_MAX=0.12

def image_similarity(source:Path, rendered:Path):
 from PIL import Image
 import numpy as np
 a=np.asarray(Image.open(source).convert('RGB').resize((320,180)),dtype=np.float64)/255.0
 b=np.asarray(Image.open(rendered).convert('RGB').resize((320,180)),dtype=np.float64)/255.0
 rmse=float(np.sqrt(np.mean((a-b)**2)))
 # Global luminance SSIM, stable without optional imaging dependencies beyond Pillow/numpy.
 x=(.2126*a[:,:,0]+.7152*a[:,:,1]+.0722*a[:,:,2]); y=(.2126*b[:,:,0]+.7152*b[:,:,1]+.0722*b[:,:,2])
 mx=float(x.mean()); my=float(y.mean()); vx=float(x.var()); vy=float(y.var()); cov=float(((x-mx)*(y-my)).mean())
 c1=.01**2; c2=.03**2
 ssim=((2*mx*my+c1)*(2*cov+c2))/((mx*mx+my*my+c1)*(vx+vy+c2))
 return {'ssim':float(ssim),'normalized_rgb_rmse':rmse,'meets_defined_threshold':ssim>=BRIDGE_SSIM_MIN and rmse<=BRIDGE_RMSE_MAX}

def compare_bridge_endpoints(base:Path, bridges:list, ffmpeg=FFMPEG, ffprobe=FFPROBE):
 """Compare each bridge's trimmed valid endpoint frames with its actual submitted endpoint PNGs."""
 from PIL import Image,ImageDraw
 tmp=base/'tmp'/'qc_bridge_endpoints'; tmp.mkdir(parents=True,exist_ok=True)
 rows=[]; panels=[]
 for b in bridges:
  bid=str(b.get('id','bridge')); video=resolve(base,b.get('video',f'bridges/{bid}/video.mp4'))
  first=resolve(base,b.get('first_frame')); last=resolve(base,b.get('last_frame'))
  rec={'bridge':bid,'video':str(video) if video else None,'source_first':str(first) if first else None,'source_last':str(last) if last else None,'state':'pending'}
  if not video or not video.is_file() or not first or not first.is_file() or not last or not last.is_file():
   rows.append(rec); continue
  try:
   count=run([ffprobe,'-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=nb_read_frames','-of','default=nw=1:nk=1',video])
   n=int(count.stdout.strip()) if count.returncode==0 and count.stdout.strip() else 0
   trim=b.get('trim_frames',b.get('trim',{})) or {}; head=int(trim.get('head',trim.get('head_frames',1))); tail=int(trim.get('tail',trim.get('tail_frames',1)))
   i0=head; i1=n-1-tail
   rec.update({'decoded_frames':n,'head_trim_frames':head,'tail_trim_frames':tail,'compared_output_indices':{'first_valid':i0,'last_valid':i1},'threshold':{'ssim_min':BRIDGE_SSIM_MIN,'normalized_rgb_rmse_max':BRIDGE_RMSE_MAX,'meaning':'coarse endpoint similarity only; not semantic identity proof'}})
   provenance=[]
   for side,src,want in (('first',first,'last'),('last',last,'first')):
    sidecar=src.with_suffix('.json'); item={'side':side,'sidecar':str(sidecar),'present':sidecar.is_file()}
    if sidecar.is_file():
     try:
      meta=json.loads(sidecar.read_text(encoding='utf-8')); item.update({'source':meta.get('source'),'source_sha256_matches':bool(meta.get('source') and Path(meta['source']).is_file() and sha(Path(meta['source']))==meta.get('source_sha256')),'image_sha256_matches':meta.get('output_sha256')==sha(src),'frame_index':meta.get('frame_index'),'decoded_frame_count':meta.get('decoded_frame_count')})
      item['is_expected_boundary']=item['frame_index']==(item['decoded_frame_count']-1 if want=='last' else 0)
     except Exception as exc: item['error']=str(exc)
    provenance.append(item)
   rec['source_boundary_provenance']=provenance
   if n<=0 or i0<0 or i1<i0: rec['state']='invalid_output_frame_range'; rows.append(rec); continue
   outs=[]
   for side,idx,src in (('first',i0,first),('last',i1,last)):
    dst=tmp/f'{bid}_{side}.png'
    ex=run([ffmpeg,'-y','-v','error','-i',video,'-vf',f"select=eq(n\\,{idx})",'-frames:v','1',dst])
    if ex.returncode or not dst.is_file(): raise RuntimeError(f'cannot decode {side} valid output frame: {ex.stderr.strip()}')
    metric=image_similarity(src,dst); rec[side]={'output_frame_index':idx,**metric}
    outs.append((side,src,dst,metric))
   rec['state']='within_threshold' if all(rec[s]['meets_defined_threshold'] for s in ('first','last')) else 'below_threshold'
   if rec['state']=='below_threshold': rec['severity']='review_required'
   if not all(x.get('present') and x.get('source_sha256_matches') and x.get('image_sha256_matches') and x.get('is_expected_boundary') for x in provenance):
    rec['source_provenance_state']='unverified'; rec['state']='unverified_source_provenance'
   else: rec['source_provenance_state']='verified'
   rows.append(rec); panels.extend((bid,*x) for x in outs)
  except Exception as exc:
   rec.update({'state':'comparison_error','error':str(exc)}); rows.append(rec)
 sheet=base/'output'/'bridge_endpoint_comparison.jpg'
 if panels:
  sheet.parent.mkdir(parents=True,exist_ok=True); w,h=960,220; canvas=Image.new('RGB',(w,h*len(panels)),'#101010');draw=ImageDraw.Draw(canvas)
  for i,(bid,side,src,dst,metric) in enumerate(panels):
   y=i*h
   for j,path in enumerate((src,dst)):
    im=Image.open(path).convert('RGB');im.thumbnail((400,180));canvas.paste(im,(j*480,y+24))
   draw.text((4,y+4),f'{bid} {side}: source | bridge frame; SSIM={metric["ssim"]:.4f}, RMSE={metric["normalized_rgb_rmse"]:.4f}',fill='white')
  canvas.save(sheet,quality=90)
 return {'threshold':{'ssim_min':BRIDGE_SSIM_MIN,'normalized_rgb_rmse_max':BRIDGE_RMSE_MAX},'results':rows,'thumbnail_sheet':str(sheet) if panels else None,'compared':len(panels),'pending':sum(r['state']=='pending' for r in rows),'below_threshold':sum(r['state']=='below_threshold' for r in rows),'comparison_errors':sum(r['state']=='comparison_error' for r in rows)}

def overlay_alpha_sample(cues):
 """Return earliest valid text cue and its midpoint in seconds/frame."""
 cue=next((c for c in cues if c.get('text') and float(c.get('duration',0))>0),None)
 if cue is None: raise ValueError('cannot sample overlay alpha without a timed text cue')
 t=float(cue.get('start',0))+float(cue['duration'])/2
 return cue,t,round(t*FPS)

def inspect(project_file:Path, allow_incomplete=False):
 base=project_file.parent; p=json.loads(project_file.read_text(encoding='utf-8')); errors=[]; warnings=[]; missing=[]; expected_frames=round(float(p.get('target_duration_seconds',p.get('target_duration',0)))*24); expected_shots=len(p.get('segments',p.get('shots',[]))); expected_bridges=max(0,expected_shots-1); fmt=p.get('format',{}); exp_w=int(fmt.get('width',3840)); exp_h=int(fmt.get('height',2160)); report={'project':p.get('id',base.name),'project_file':str(project_file),'expected':{'fps':24,'resolution':f'{exp_w}x{exp_h}','duration_seconds':float(p.get('target_duration_seconds',p.get('target_duration',0))),'frames':expected_frames,'shots':expected_shots,'bridges':expected_bridges,'timeline_bpm':int(p.get('music',{}).get('bpm',120))},'checks':{},'assets':{},'manual_review':{x:'pending' for x in MANUAL_PENDING},'errors':errors,'warnings':warnings,'missing_assets':missing}
 check(p.get('schema_version')==2,'project schema_version must be 2',errors)
 segs=p.get('segments',p.get('shots',[])); bridges=p.get('bridges',[])
 check(len(segs)==expected_shots,f'expected {expected_shots} narrative segments, found {len(segs)}',errors); check(len(bridges)==expected_bridges,f'expected {expected_bridges} bridges, found {len(bridges)}',errors)
 report['checks']['segment_counts']={'shots':len(segs),'bridges':len(bridges)}
 cues=p.get('text_cues',[])
 font_checks=[{'id':c.get('id'),'label':c.get('text'),'font':c.get('font'),'present':bool(c.get('font') and Path(c['font']).is_file())} for c in cues]
 report['checks']['text_cues']={'count':len(cues),'labels_present':all(bool(c.get('text')) for c in cues),'fonts':font_checks,'fonts_present':all(x['present'] for x in font_checks)}
 check(len(cues)>0 and report['checks']['text_cues']['labels_present'],'text cues are missing labels',errors)
 if font_checks and not report['checks']['text_cues']['fonts_present']: warnings.append('one or more cue fonts are unavailable on this machine')
 # Inventory primary assets and provenance without treating absent in-progress outputs as passes.
 inventory=[]
 for pattern in ('keyframes/**/*.png','clips/**/*.mp4','bridges/**/*.mp4','frames/boundaries/*.png','audio/**/*.wav','text/overlay/*'):
  for f in sorted(base.glob(pattern)):
   if f.is_file(): inventory.append({'path':f.relative_to(base).as_posix(),'bytes':f.stat().st_size,'sha256':sha(f)})
 report['source_inventory']=inventory
 # V1 comparison uses hashes only; never reads or reuses V1 media content.
 prior_hash=set()
 for prev in ('white-gloves','white-gloves-v2','white-gloves-v3','white-gloves-v4'):
  vprev=ROOT/'data/film-projects'/prev
  if vprev.exists():
   for pat in ('keyframes/**/*.png','clips/**/*.mp4','bridges/**/*.mp4','videos/**/*.mp4'):
    for f in vprev.glob(pat):
     try:prior_hash.add(sha(f))
     except OSError:pass
 candidates=[x for x in inventory if x['path'].startswith(('keyframes/','clips/','bridges/'))]
 dup=[x['path'] for x in candidates if x['sha256'] in prior_hash]
 report['checks']['prior_version_hash_independence']={'prior_hashes_read_only':len(prior_hash),'new_assets_checked':len(candidates),'matching_paths':dup,'passed':not dup}
 check(not dup,'V5 keyframe/video hash matches V1-V4 generated media',errors)
 # Beat-grid structural audit against timeline starts and beat map.
 tlpath=base/'timeline.json'; bpath=base/'audio/beat_map.json'
 if tlpath.exists() and bpath.exists():
  tl=json.loads(tlpath.read_text(encoding='utf-8')); bm=json.loads(bpath.read_text(encoding='utf-8')); bpm=float(bm.get('bpm',0)); period=60/bpm if bpm>0 else 0; events=[]
  for u in (tl.get('units') or tl.get('beat_units') or []):
   if not period: continue
   if 'aligned_beat' in u and 'start' in u:
    err=abs(float(u['start'])-float(u['aligned_beat'])*period)*FPS; beat=float(u['aligned_beat'])
   else:
    frame=int(u.get('start_frame',0)); beat=round((frame/FPS)/period); err=abs(frame-beat*period*FPS)
   events.append({'id':u.get('id'),'frame':u.get('start_frame'),'beat':beat,'error_frames':err})
  maxerr=max((e['error_frames'] for e in events),default=math.inf); beat_list=bm.get('beats',[]); intervals=[float(y)-float(x) for x,y in zip(beat_list,beat_list[1:])]; beatspacing=all(abs(x-period)<=1e-6 for x in intervals)
  expected_bpm=float(p.get('music',{}).get('bpm',120))
  report['checks']['beatgrid']={'bpm':bpm,'expected_bpm':expected_bpm,'beat_count':len(beat_list),'events':events,'max_key_event_error_frames':maxerr,'beat_spacing_valid':beatspacing,'passed':abs(bpm-expected_bpm)<1e-6 and bpm>=120 and bool(events) and maxerr<=1 and beatspacing}
  check(abs(bpm-expected_bpm)<1e-6 and bpm>=120 and bool(events) and maxerr<=1 and beatspacing,'beatgrid: timeline cut/transition starts or beat spacing exceed the 1-frame grid at project BPM',errors)
 else: missing.extend(str(x.relative_to(base)) for x in (tlpath,bpath) if not x.exists())
 # All bridge SFX references must resolve.
 sfx=[]
 for b in bridges:
  f=resolve(base,b.get('sfx')); ok=bool(f and f.is_file() and f.stat().st_size>44); sfx.append({'bridge':b.get('id'),'path':str(f) if f else None,'present':ok})
 report['checks']['bridge_sfx']={'coverage':sfx,'covered':sum(x['present'] for x in sfx),'required':len(bridges),'passed':len(sfx)==expected_bridges and all(x['present'] for x in sfx)}
 if not report['checks']['bridge_sfx']['passed']:
  warnings.append('bridge SFX files are incomplete')
 # Compare bridge valid frames after the core's one-frame head/tail trims against its exact normalized source boundary PNGs.
 bridge_endpoint_qc=compare_bridge_endpoints(base,bridges)
 report['checks']['bridge_endpoints']=bridge_endpoint_qc
 if bridge_endpoint_qc['below_threshold']: warnings.append(f"{bridge_endpoint_qc['below_threshold']} bridge endpoint(s) fall below the documented similarity threshold; HappyWan 仅验证单图首帧条件输入，尾帧相似度仅作实测记录并交人工复核（不计为自动化通过）")
 report['checks']['bridge_endpoint_policy']={'api_input':'single_image_first_frame_only_verified','below_threshold_count':bridge_endpoint_qc['below_threshold'],'note':'尾帧条件未验证；端点相似度实测记录，人工项保持 pending'}
 if bridge_endpoint_qc['comparison_errors']: check(False,'one or more bridge endpoint comparisons failed to decode',errors); warnings.append(f"{bridge_endpoint_qc['comparison_errors']} bridge endpoint comparison(s) could not be computed")
 if any(r.get('source_provenance_state')=='unverified' for r in bridge_endpoint_qc['results']): check(False,'one or more bridge endpoint source images lack verified normalization provenance',errors); warnings.append('one or more bridge endpoint images lack verified normalization provenance sidecars')
 if bridge_endpoint_qc['pending']: warnings.append(f"{bridge_endpoint_qc['pending']} bridge endpoint comparison(s) pending generated bridge/source frames")
 # Check relevant production outputs when present; absence stays pending, never PASS.
 tlunits=[]
 if tlpath.exists(): tlunits=json.loads(tlpath.read_text(encoding='utf-8')).get('units',[])
 unit_results=[]
 for u in tlunits:
  f=resolve(base,u.get('source')); rec={'id':u.get('id'),'kind':u.get('kind'),'path':str(f) if f else None,'present':bool(f and f.is_file())}
  if f and f.is_file():
   try:
    pr=stream_report(f); vs=next((s for s in pr['streams'] if s['codec_type']=='video'),{}); rate=vs.get('avg_frame_rate','0/1'); rec.update(pr)
    decoded=run([FFPROBE,'-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=nb_read_frames','-of','default=nw=1:nk=1',f],timeout=300)
    frames=int(decoded.stdout.strip() or 0) if decoded.returncode==0 else 0; rec['decoded_frames']=frames
    expected=int(u.get('planned_frames',int(u.get('end_frame_exclusive',0))-int(u.get('start_frame',0))))
    if u.get('kind')=='shot': check(frames==expected,f"{u.get('id')} normalized shot frame count {frames} != planned {expected}",errors)
    else:
     head=int(u.get('head_frames',1)); tail=int(u.get('tail_frames',1)); usable=frames-head-tail; padding=int(u.get('end_padding_clone_frames',0))
     check(bridge_frame_budget_ok(frames,head,tail,expected,padding),f"{u.get('id')} bridge frame budget is inconsistent: decoded={frames}, trim={head}+{tail}, planned={expected}, padding={padding}",errors)
    check(vs.get('width',0)>0 and vs.get('height',0)>0,f"{u.get('id')} has invalid source dimensions",errors)
    check(rate in ('24/1','24000/1001') or float(rate.split('/')[0])/float(rate.split('/')[1])==24,f"{u.get('id')} is not 24fps",errors)
   except Exception as e: rec['probe_error']=str(e); errors.append(f"cannot probe {u.get('id')}: {e}")
  else: missing.append(str(f) if f else f"timeline unit {u.get('id')} has no source")
  unit_results.append(rec)
 report['assets']['timeline_units']=unit_results
 # timeline count exact budget
 if tlpath.exists():
  tl=json.loads(tlpath.read_text(encoding='utf-8')); frames=tl.get('total_frames',sum(int(u.get('end_frame',0))-int(u.get('start_frame',0)) for u in tl.get('units',[])))
  report['checks']['timeline_frames']={'actual':frames,'expected':expected_frames,'passed':frames==expected_frames}; check(frames==expected_frames,f'timeline must total {expected_frames} frames, got {frames}',errors)
 # V5 专项静态检查：源剧本、720P 规格、自然语言提示词、无手机、女主绑定、桥段输入方式
 try:
  src_script=str(p.get('source_script',''))
  check(src_script=='v5素材/最终版-白手套_剧本与24镜分镜表(2).docx',f'V5 source_script 记录不正确：{src_script}',errors)
  src_file=ROOT/src_script
  check(src_file.is_file() and sha(src_file)==p.get('source_script_sha256'),'V5 source_script 文件缺失或 SHA-256 与项目记录不一致',errors)
  check(exp_w==1280 and exp_h==720,'V5 目标分辨率必须为 1280x720 (720P 16:9)',errors)
  missing_keyframes=[]
  for s in segs:
   for which in ('first','last'):
    kp=resolve(ROOT,(s.get('source_keyframes') or {}).get(which))
    if not kp or not kp.is_file(): missing_keyframes.append(f"{s.get('id')}:{which}")
  report['checks']['v5_v4_reference_keyframes']={'expected':len(segs)*2,'missing':missing_keyframes,'passed':not missing_keyframes,'note':'V5 不重做关键帧，直接引用 V4 已确认 48 张关键帧作为首帧条件/视觉参考'}
  check(not missing_keyframes,'V5 引用的 V4 关键帧缺失：'+str(missing_keyframes[:5]),errors)
  vinfo=p.get('video',{})
  check(vinfo.get('model')=='HappyWan official','V5 视频模型必须为 HappyWan official',errors)
  check(vinfo.get('resolution')=='720p' and vinfo.get('aspect_ratio')=='16:9','V5 API 参数必须为 720p / 16:9',errors)
  prompt_errors=[]; phone_refs=[]
  for s in segs:
   pr=str(s.get('prompt',''))
   if 'integrated_multimodal_description:' in pr or 'overall_soundscape:' in pr or 'non_diegetic_music:' in pr: prompt_errors.append(s['id']+':残留H3三字段')
   if '手机' not in pr or '不得出现手机' not in pr: prompt_errors.append(s['id']+':缺少无手机约束')
   if '字幕' not in pr or '水印' not in pr: prompt_errors.append(s['id']+':缺少禁字幕水印约束')
   for n in (s.get('refs',{}).get('start') or []):
    if '手机' in str(n): phone_refs.append((s['id'],n))
  for b in bridges:
   pr=str(b.get('prompt',''))
   if 'integrated_multimodal_description:' in pr or 'non_diegetic_music:' in pr: prompt_errors.append(str(b.get('id'))+':桥段残留H3三字段')
   if not b.get('api_image_input'): prompt_errors.append(str(b.get('id'))+':未记录图片输入能力')
  report['checks']['v5_prompt_policy']={'source_script':src_script,'source_script_sha256':p.get('source_script_sha256'),'errors':prompt_errors,'phone_refs':phone_refs,'passed':not prompt_errors and not phone_refs}
  check(not prompt_errors,'V5 提示词策略检查失败：'+'; '.join(prompt_errors[:8]),errors)
  check(not phone_refs,'V5 镜头参考包含手机素材：'+str(phone_refs[:5]),errors)
 except Exception as e: errors.append(f'V5 静态检查异常：{e}')
 # final render audio/video checks
 final=resolve(base,p.get('render',{}).get('final_output','output/white-gloves-v5.mp4'))
 if final and final.exists():
  try:
   expected_inputs={'project':project_file,'base':base/'output/base_picture.mp4','overlay':resolve(base,p.get('render',{}).get('overlay','text/overlay/overlay_alpha.mov')),'composer':ROOT/'scripts/film_v2_overlay.py'}
   mix=base/'audio/mix.wav'
   if mix.exists():expected_inputs['audio']=mix
   final_manifest=final_manifest_status(final,expected_inputs);report['checks']['final_manifest']=final_manifest;check(final_manifest['current'],'final render manifest is missing, stale, or mismatched',errors)
   pr=stream_report(final); report['assets']['final_video']=pr; vs=next((s for s in pr['streams'] if s['codec_type']=='video'),{}); aud=next((s for s in pr['streams'] if s['codec_type']=='audio'),{})
   count=run([FFPROBE,'-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=nb_read_frames','-of','default=nw=1:nk=1',final],timeout=900)
   decoded=int(count.stdout.strip() or 0) if count.returncode==0 else 0
   report['checks']['final_frame_count']={'decoded_frames':decoded,'expected_frames':expected_frames,'passed':decoded==expected_frames};check(decoded==expected_frames,f'final decoded frame count must be {expected_frames}, got {decoded}',errors)
   check(vs.get('width')==exp_w and vs.get('height')==exp_h,f'final video resolution is not {exp_w}x{exp_h}',errors)
   check(vs.get('avg_frame_rate')=='24/1','final video is not exactly 24fps',errors)
   check(aud.get('sample_rate')=='48000','final audio sample rate is not 48kHz',errors)
   r=run([FFMPEG,'-hide_banner','-i',final,'-vn','-af','loudnorm=I=-14:TP=-1:LRA=11:print_format=json','-f','null','-'],timeout=900)
   matches=list(re.finditer(r'\{\s*"input_i"\s*:\s*"[^"]+".*?\n\}',r.stderr,re.S))
   if matches:
    ln=json.loads(matches[-1].group()); I=float(ln['input_i']); TP=float(ln['input_tp']); ok=abs(I+14)<=1 and TP<=-1
    report['checks']['loudness']={'input_i_lufs':I,'input_tp_dbtp':TP,'target_i_lufs':-14,'target_tp_dbtp':-1,'passed':ok}; check(ok,f'final loudness violation: {I:.2f} LUFS, {TP:.2f} dBTP',errors)
   else: warnings.append('loudnorm analysis unavailable; final loudness not verified')
  except Exception as e: errors.append(f'final media QC failed: {e}')
 else: missing.append(str(p.get('render',{}).get('final_output','output/white-gloves-v5.mp4'))+' (final render pending)')
 # Overlay is intentionally transparent before its first cue; sample the midpoint of the earliest actual cue.
 # Temporary extracted alpha frame lives under the project directory.
 overlay=resolve(base,p.get('render',{}).get('overlay','text/overlay/overlay_alpha.mov'))
 if overlay and overlay.exists():
  try:
   o=stream_report(overlay); report['assets']['overlay']=o; vs=next((s for s in o['streams'] if s['codec_type']=='video'),{}); pix=vs.get('pix_fmt','')
   check('444' in pix,'overlay is not ProRes 4444/alpha pixel format',errors)
   check(vs.get('width')==exp_w and vs.get('height')==exp_h,f'overlay resolution is not {exp_w}x{exp_h}',errors)
   tmp=base/'tmp';tmp.mkdir(exist_ok=True); png=tmp/'qc_overlay_alpha.png'
   sample_cue,sample_time,sample_frame=overlay_alpha_sample(cues)
   r=run([FFMPEG,'-y','-v','error','-ss',f'{sample_time:.6f}','-i',overlay,'-frames:v','1','-vf','alphaextract,format=gray','-update','1',png])
   if r.returncode==0 and png.exists():
    try:
     from PIL import Image,ImageStat
     im=Image.open(png).convert('L'); lo,hi=im.getextrema(); result={'sample_cue_id':sample_cue.get('id'),'sample_cue_text':sample_cue.get('text'),'sample_time_seconds':sample_time,'sample_frame':sample_frame,'min_alpha':lo,'max_alpha':hi,'has_transparent_and_visible_pixels':lo==0 and hi>0}; report['checks']['overlay_alpha']=result;check(result['has_transparent_and_visible_pixels'],'overlay alpha sample lacks transparent or visible pixels',errors)
    finally: png.unlink(missing_ok=True)
   else: warnings.append('could not extract overlay alpha sample')
  except Exception as e: errors.append(f'overlay QC failed: {e}')
 else: missing.append(str(p.get('render',{}).get('overlay','text/overlay/overlay_ink_v3_hero.mov')))
 auto_status='FAIL' if errors else ('INCOMPLETE' if missing else 'PASS')
 manual_pending=any(v=='pending' for v in report['manual_review'].values())
 report['automated_status']=auto_status
 report['status']='FAIL' if errors else ('INCOMPLETE' if missing or manual_pending else 'PASS')
 if missing: warnings.append('missing assets are pending, not passed')
 if manual_pending: warnings.append('automated checks passed, but manual review is still pending')
 report['errors']=errors; report['warnings']=warnings; report['missing_assets']=missing
 return report

def contact_sheet(project_file:Path,out:Path):
 try:
  from PIL import Image,ImageDraw
 except ImportError:return False
 base=project_file.parent; paths=sorted(f for f in (base/'keyframes').glob('**/*.png') if not any(part.lower().startswith('rejected') for part in f.relative_to(base/'keyframes').parts))[:20]
 if not paths: return False
 thumbs=[]
 for f in paths:
  try:
   im=Image.open(f).convert('RGB');im.thumbnail((320,180));thumbs.append((f,im.copy()))
  except Exception:pass
 if not thumbs:return False
 canvas=Image.new('RGB',(640,math.ceil(len(thumbs)/2)*210),'#151515');d=ImageDraw.Draw(canvas)
 for i,(f,im) in enumerate(thumbs):
  x=(i%2)*320;y=(i//2)*210;canvas.paste(im,(x,y));d.text((x+4,y+182),str(f.relative_to(base)),fill='white')
 canvas.save(out,quality=88);return True

def main(argv=None):
 ap=argparse.ArgumentParser(description='白手套 V5 结构与媒体质检')
 ap.add_argument('--project',required=True,help='V2 project id or project.json');ap.add_argument('--allow-incomplete',action='store_true',help='return success while expected production assets are still pending')
 a=ap.parse_args(argv); pf=project_path(a.project); base=pf.parent; out=base/'output';out.mkdir(exist_ok=True)
 try: report=inspect(pf,a.allow_incomplete)
 except Exception as e:
  report={'status':'FAIL','project_file':str(pf),'errors':[str(e)],'warnings':[],'missing_assets':[],'manual_review':{x:'pending' for x in MANUAL_PENDING}}
 (out/'qc_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 contact_sheet(pf,out/'qc_contact_sheet.jpg')
 print(json.dumps(report,ensure_ascii=False,indent=2))
 return 1 if report['status']=='FAIL' or (report['status']=='INCOMPLETE' and not a.allow_incomplete) else 0
if __name__=='__main__': raise SystemExit(main())
