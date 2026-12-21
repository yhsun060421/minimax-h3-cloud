#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 V5 修订版 text_cues / project.json（新时间线），保持原 V5 不变。"""
import json, subprocess, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'data/film-projects/white-gloves-v5'
DST=ROOT/'data/film-projects/white-gloves-v5-fixed'
FPS=24
meta=json.loads((DST/'tmp/edit_meta.json').read_text(encoding='utf-8'))
segs=meta['segments']; lens=meta['raw_segment_frames']
tfs=meta.get('transition_frames_list') or [int(meta['transition_frames'])]*(len(lens)-1)
starts=[]; cur=0
for i,n in enumerate(lens):
    if i>0: cur += lens[i-1]-int(tfs[i-1])
    starts.append(cur)
def map_t(t):
    for i,(_,a,b,_) in enumerate(segs):
        if a-1e-6 <= t < b+1e-6:
            return round((starts[i]+(t-a)*FPS)/FPS,3)
    return None
total=meta['total_seconds']
# 新音乐段落：把原 V5 sections 裁切并映射到保留片段
p_old=json.loads((SRC/'project.json').read_text(encoding='utf-8'))
src_script='v5素材/最终版-白手套_剧本与24镜分镜表(2).docx'
src_sha=hashlib.sha256((ROOT/src_script).read_bytes()).hexdigest()
sec_out=[]
for i,(_,a,b,_) in enumerate(segs):
    for s in p_old['music']['sections']:
        x=max(a,float(s['start'])); y=min(b,float(s['end']))
        if y-x<=0.2: continue
        ns=(round((starts[i]+(x-a)*FPS)/FPS,3), round((starts[i]+(y-a)*FPS)/FPS,3), float(s['intensity']), s['name'])
        if sec_out and sec_out[-1][2]==ns[2] and abs(sec_out[-1][1]-ns[0])<0.02:
            sec_out[-1]=(sec_out[-1][0],ns[1],ns[2],sec_out[-1][3])
        else: sec_out.append(ns)
sections=[dict(name=n,start=a,end=b,intensity=I) for a,b,I,n in sec_out]
# 保留桥段映射（用于 Ink 桥段脉冲）
bridges=[]
for u in p_old['timeline']['units']:
    if u.get('kind')!='bridge': continue
    a=float(u['start']); b=float(u['end'])
    if a>=min(s for _,s,e,_ in segs) and map_t(a) is not None and map_t(b-0.001) is not None:
        ns=map_t(a); ne=round(ns+(b-a),3)
        if ne<=total+0.01: bridges.append(dict(start=ns,end=min(total,ne),id=u['id']))
# 文本 cue：从修订版配音报告重建（所有保留语音均有字幕）
rep=json.loads((DST/'audio/dialogue_report.json').read_text(encoding='utf-8'))
evs={e['id']:e for e in json.loads((DST/'dialogue_events.json').read_text(encoding='utf-8'))}
# 原 V5 cue 样式表
old_cues=json.loads((SRC/'text/text_cues.json').read_text(encoding='utf-8'))
cue_by_event={'G01-dl1':'v4mono01','G02-dl1':'v4mono02','G04-dl1':'v4mono04','G06-dl1':'v5sub01','G07-dl1':'v4mono05',
 'G12-dl1':'v4mono06','G13-dl1':'v5sub03','G14-dl1':'v4mono07','G16-dl1':'v4mono08','G18-dl1_p1':'v4rec09','G18-dl1_p2':'v4rec10',
 'G19-dl1':'v5sub05','G22-dl1':'v4mono11','G24new-dl1':'v4mono12'}
old_map={c['id']:c for c in old_cues}
new_cues=[]
title_start=round(total-2.0,3)
for l in rep['lines']:
    ev=evs.get(l['event']) or {}
    text=(ev.get('clean_text') or ev.get('text') or l['text']).strip()
    if l['event']=='G18-dl1':
        text='我是你丈夫。' if str(l['id']).endswith('_p1') else '你敢举报我？'
    # 去掉可能的 tag（clean_text 已无 tag）
    orig_id=cue_by_event.get(l['id']) or cue_by_event.get(l['event'])
    base=old_map.get(orig_id) if orig_id else None
    if l['speaker']=='S1':
        if base and base.get('kind') in ('monologue','recording'):
            art=list(base.get('art') or [0,.5,.5,.11,.02,0]); style=base.get('style','blood_smoke'); emphasis=base.get('emphasis','')
            seed=base.get('seed',6100)
            size=float(art[3])
        else:
            art=[0,0.5,0.52,0.105,0.020,2]; style='blood_smoke'; emphasis='争吵'; seed=6800; size=0.105
        # 时长覆盖语音，至少 1.8s；不越过下一 chunk/镜头/标题
        end_limit=float(ev.get('shot_end', l['start_seconds']+l['duration_seconds']+0.3))-0.05
        if l['event']=='G18-dl1' and l['id'].endswith('_p1'):
            end_limit=min(float(ev['chunk_starts'][1])-0.08,end_limit) if ev.get('chunk_starts') else end_limit
        if l['event']=='G24new-dl1':
            end_limit=min(end_limit,title_start-0.05)
            emphasis='没有争吵'
            size=0.105; art[3]=size
        dur=max(1.8, float(l['duration_seconds'])+0.22)
        dur=min(dur, max(0.9,end_limit-float(l['start_seconds'])))
        cue=dict(id=orig_id or 'v5fixed_'+l['id'], text=text, emphasis=emphasis,
                 start=round(float(l['start_seconds']),3), duration=round(dur,3),
                 end=round(float(l['start_seconds'])+dur,3),
                 start_frame=round(float(l['start_seconds'])*FPS), end_frame=round((float(l['start_seconds'])+dur)*FPS),
                 art=art, style=style, seed=seed, position='center', scale=size, color='#a80b16',
                 font='C:/Windows/Fonts/msyhbd.ttc', kind=('recording' if orig_id and old_map.get(orig_id,{}).get('kind')=='recording' else 'monologue'))
        new_cues.append(cue)
    else:
        base_art=list(base.get('art') or [0,0.5,0.855,0.06,0.010,0])
        size=0.060 if len(text)<=16 else (0.055 if len(text)<=21 else 0.050)
        base_art[3]=size
        end_limit=float(ev.get('shot_end', l['start_seconds']+l['duration_seconds']+0.3))-0.05
        dur=min(max(1.0,float(l['duration_seconds'])+0.28),max(0.8,end_limit-float(l['start_seconds'])))
        cue=dict(id=orig_id or 'v5fixedsub_'+l['id'], text=text, emphasis='',
                 start=round(float(l['start_seconds']),3), duration=round(dur,3),
                 end=round(float(l['start_seconds'])+dur,3),
                 start_frame=round(float(l['start_seconds'])*FPS), end_frame=round((float(l['start_seconds'])+dur)*FPS),
                 art=base_art, style=base.get('style','blood_smoke') if base else 'blood_smoke', seed=(base or {}).get('seed',6500),
                 position='bottom', scale=size, color='#e8e1d2', font='C:/Windows/Fonts/msyhbd.ttc', kind='subtitle',
                 speaker=l['speaker'], event=l['event'])
        new_cues.append(cue)
# 片名
new_cues.append(dict(id='v4title', text='白手套', emphasis='手套', start=title_start, duration=2.0,
                     end=round(total,3), start_frame=round(title_start*FPS), end_frame=round(total*FPS),
                     art=[0,0.5,0.5,0.42,0.045,4], style='blood_smoke', seed=6301, position='center',
                     scale=0.42, color='#a80b16', font='C:/Windows/Fonts/msyhbd.ttc', kind='title'))
new_cues.sort(key=lambda c:(float(c['start']),c['id']))
# 最小间隙检查（最多2个同时活跃）
(DST/'text').mkdir(parents=True,exist_ok=True)
(DST/'text/text_cues.json').write_text(json.dumps(new_cues,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
# project.json
proj=dict(schema_version=2,version=3,id='white-gloves-v5-fixed',title='白手套 · 第五版最终修订（慢进场·删闪帧·奖杯闷响·删警员镜头并移独白·慢转场）',
    fps=FPS,target_duration=total,target_duration_seconds=total,
    source_script=src_script,source_script_sha256=src_sha,
    format=dict(width=1280,height=720,fps=FPS,target_duration_seconds=total,loudness_lufs=-14,true_peak_dbtp=-1),
    video={**(p_old.get('video') or {}),'aspect_ratio':'16:9','resolution':'720p','megapixels':0.98,'high_duration_megapixels':0.8,'source_native_resolution':'1280x720 (720P 16:9)'},
    characters=p_old.get('characters'),dialogue_policy=p_old.get('dialogue_policy'),
    music=dict(mode='single_continuous_track',duration_seconds=total,bpm=180,master='audio/bgm.wav',beat_map='audio/beat_map.json',
               source='varied sorrowful solo violin/cello/piano real recordings (Freesound CC0 via vibe-motion/sound skill), lower volume, no repetitive motif',seed=20261219,sections=sections),
    text_cues=new_cues,
    timeline=dict(fps=FPS,units=[dict(id=b['id'],kind='bridge',start=b['start'],end=b['end']) for b in bridges],beat_map='audio/beat_map.json',total_frames=meta['total_frames']),
    render=dict(width=1280,height=720,fps=FPS,duration_seconds=total,overlay='text/overlay/overlay_ink_v3_hero.mov',
                final_output='output/white-gloves-v5-fixed.mp4',overlay_engine='Ink V3 Hero shader renderer at 1280x720',
                seed=20261219,color_grade=p_old['render']['color_grade']),
    provenance=dict(source='V5 HappyWan official clips/bridges edited per user timecode fixes; V4 untouched; 第三轮最终修缮',edit_meta=meta,
                    voice='火山方舟/豆包语音合成大模型3.0 (doubao-seed-tts-3.0), emotional instructions + inline tags; 三轮：删G23镜头，G24画面改为林默独白“警察同志，楼上很安静，没有争吵。”，删除“真的什么都没有”；S2/S4声线沿用二轮',
                    music='Freesound CC0 real sad violin/cello/piano, varied, lower level'))
(DST/'project.json').write_text(json.dumps(proj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
beat_units=[dict(id=f'seg{i+1:02d}',start_frame=starts[i],aligned_beat=round(starts[i]/(FPS*60/180),3)) for i in range(len(starts))]
(DST/'timeline.json').write_text(json.dumps(dict(fps=FPS,total_frames=meta['total_frames'],total_seconds=total,units=[],beat_units=beat_units,note='V5 原片按用户时间码剪除/裁剪后的固定时间线；units 为空，beat_units 记录保留片段起点以校验 180BPM 节拍网格；完整剪辑元数据见 project.json.provenance.edit_meta 与 tmp/edit_meta.json'),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('cues',len(new_cues),'bridges',len(bridges),'sections',sections)
for c in new_cues: print(c['id'],c['kind'],c['text'][:26],c['start'],c['duration'],'size',c['art'][3])
