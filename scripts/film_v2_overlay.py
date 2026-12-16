#!/usr/bin/env python3
"""Deterministic Pillow/numpy V2 horror typography overlay renderer."""
from __future__ import annotations
import argparse, hashlib, json, math, shutil, subprocess, sys
from pathlib import Path
from typing import Any
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
FPS=24
DEFAULT_W,DEFAULT_H,DEFAULT_DURATION,DEFAULT_SEED=3840,2160,124.0,241217

def sha256_file(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def sha256_bytes(b): return hashlib.sha256(b).hexdigest()
def project_path(value):
    p=Path(value)
    if p.suffix.lower()==".json" and p.exists(): return p.resolve()
    if p.exists() and p.is_dir(): return (p/"project.json").resolve()
    p=Path(__file__).resolve().parents[1]/"data"/"film-projects"/str(value)/"project.json"
    if p.exists(): return p.resolve()
    raise FileNotFoundError(f"project.json not found for {value!r}")
def load_project(value):
    p=project_path(value); return json.loads(p.read_text(encoding="utf-8")),p
def load_cues(project, project_file):
    cues=project.get("text_cues")
    if cues is None:
        for rel in ("text/text_cues.json","text_cues.json"):
            f=project_file.parent/rel
            if f.exists(): cues=json.loads(f.read_text(encoding="utf-8")); break
    if cues is None:return []
    if isinstance(cues,dict): cues=cues.get("cues",cues.get("text_cues",[]))
    if not isinstance(cues,list): raise ValueError("text_cues must be a list or object containing cues")
    return [dict(c) for c in cues]
def num(v,d=0.0):
    try:return float(v)
    except (TypeError,ValueError):return d
def cue_frames(c):
    sf=c.get("start_frame",c.get("frame_start")); df=c.get("duration_frames",c.get("frame_duration"))
    if sf is not None:
        sf=int(sf); ef=sf+int(df) if df is not None else int(c.get("end_frame",sf+round(num(c.get("duration"),1)*FPS)))
    else:
        sf=round(num(c.get("start"))*FPS); ef=round(num(c.get("end",sf/FPS+num(c.get("duration"),1))*FPS))
    return int(sf),max(int(sf)+1,int(ef))
def find_font(preferred=None):
    if preferred and Path(str(preferred)).exists(): return str(Path(str(preferred)))
    names=([str(preferred)] if preferred else [])+["msyhbd.ttc","msyh.ttc","simhei.ttf","simsun.ttc","Deng.ttf","arial.ttf"]; root=Path("C:/Windows/Fonts")
    for n in names:
        p=root/n
        if p.exists():return str(p)
    if root.exists():
        for p in list(root.glob("*.ttf"))+list(root.glob("*.ttc")):
            if any(x in p.name.lower() for x in ("yahei","hei","song","deng","noto")):return str(p)
    return ""
def rgba(v,a=255):
    if isinstance(v,(list,tuple)) and len(v)>=3:return tuple(max(0,min(255,int(x))) for x in (*v[:3],a))
    s=str(v or "#8b0000").lstrip("#"); s="".join(x*2 for x in s) if len(s)==3 else s
    try:return int(s[:2],16),int(s[2:4],16),int(s[4:6],16),a
    except (ValueError,IndexError):return 139,0,0,a
def ease(t):t=max(0,min(1,t));return t*t*(3-2*t)
def style(c):
    s=c.get("style",{})
    if isinstance(s,str):s={"effect":s}
    s=dict(s); s.setdefault("effect",c.get("effect",c.get("kind","blood_smoke"))); s.setdefault("position",c.get("position","center")); s.setdefault("scale",c.get("scale",1)); s.setdefault("color",c.get("color","#8b0000")); return s
def pos(v,w,h):
    if isinstance(v,(list,tuple)) and len(v)>=2:
        return (int(float(v[0])*w),int(float(v[1])*h)) if max(abs(float(v[0])),abs(float(v[1])))<=1 else (int(v[0]),int(v[1]))
    q={"center":(.5,.5),"center_lower":(.5,.72),"lower_third":(.5,.78),"upper_left":(.20,.26),"upper_right":(.80,.26),"center_upper":(.5,.3),"upper_center":(.5,.3),"left":(.22,.52),"right":(.78,.52),"top":(.5,.18),"bottom":(.5,.84),"third":(.5,.67)}.get(str(v).lower().replace("-","_"),(.5,.5)); return int(q[0]*w),int(q[1]*h)
def mask_text(text,font_path,size,tracking=0):
    font=ImageFont.truetype(font_path,size) if font_path else ImageFont.load_default()
    if tracking<=0:
        b=font.getbbox(text); m=Image.new("L",(max(2,b[2]-b[0]+12),max(2,b[3]-b[1]+12))); ImageDraw.Draw(m).text((6-b[0],6-b[1]),text,font=font,fill=255); return m
    widths=[font.getlength(x) for x in text]; asc,desc=font.getmetrics() if hasattr(font,"getmetrics") else (size,0); m=Image.new("L",(int(sum(widths)+tracking*(len(text)-1)+16),asc+desc+18)); d=ImageDraw.Draw(m); x=8
    for ch,cw in zip(text,widths):d.text((int(x),7),ch,font=font,fill=255);x+=cw+tracking
    return m
def colored(m,col):
    o=Image.new("RGBA",m.size,col[:3]+(0,));o.putalpha(m.point(lambda x:int(x*col[3]/255)));return o
def paste(canvas,layer,xy):
    full=Image.new("RGBA",canvas.size);full.alpha_composite(layer,(int(xy[0]-layer.width/2),int(xy[1]-layer.height/2)));return Image.alpha_composite(canvas,full)
def ink_cloud(canvas,xy,m,rng,progress=1.0):
    l=Image.new("RGBA",canvas.size);d=ImageDraw.Draw(l,"RGBA");rad=max(8,int(max(m.size)*(.12+.45*progress)))
    for _ in range(20):
        ang=float(rng.uniform(0,math.tau));dist=float(rng.uniform(.22,1))*rad;r=max(2,int(rng.uniform(.04,.22)*rad));x=int(xy[0]+math.cos(ang)*dist);y=int(xy[1]+math.sin(ang)*dist);d.ellipse((x-r,y-r,x+r,y+r),fill=(78,0,11,int(rng.uniform(12,40))))
    return Image.alpha_composite(canvas,l.filter(ImageFilter.GaussianBlur(max(2,rad//14))))
def droplets(canvas,xy,m,rng,progress=1.0):
    l=Image.new("RGBA",canvas.size);d=ImageDraw.Draw(l,"RGBA")
    for _ in range(10):
        x=int(xy[0]+rng.normal(0,max(2,m.width*.38)));y=int(xy[1]+rng.normal(0,max(2,m.height*.30))+progress*m.height*.24);r=max(1,int(rng.uniform(1,4)));d.ellipse((x-r,y-r,x+r,y+r*2),fill=(123,0,21,int(rng.uniform(45,135))))
    return Image.alpha_composite(canvas,l)
def render_frame(cues,frame,width,height,seed=DEFAULT_SEED):
    canvas=Image.new("RGBA",(width,height))
    for cue_idx,cue in enumerate(cues):
        rng=np.random.default_rng((int(seed)+cue_idx*10007+int(cue.get("seed",0)))&0xffffffff)
        sf,ef=cue_frames(cue)
        if not sf<=frame<ef:continue
        p=(frame-sf)/max(1,ef-sf-1); total=max(1,ef-sf); fade=min(1,(frame-sf)/max(1,min(8,total//5)))*min(1,(ef-frame)/max(1,min(8,total//5)))
        s=style(cue); effect=str(s.get("effect","blood_smoke")).lower(); effect={"blood_bleed_serif":"blood_smoke","smoke_and_blood_dissolve":"blood_smoke","blood":"blood_smoke","title":"blood_smoke","ink":"ink_bloom","ink_diffuse":"ink_bloom","rgb_glitch_text":"glitch","vhs":"glitch","tracking":"tracking_reveal","typewriter":"tracking_reveal","mask_reveal":"tracking_reveal"}.get(effect,effect)
        text=str(cue.get("text",""));
        if not text:continue
        scale=max(.01,num(s.get("scale"),1));is_title=(cue.get("kind")=="title" or cue.get("id")=="t13" or text=="白手套"); base_frac=scale if scale<0.5 else ((180 if is_title or len(text)<=5 else 72)/2160); size=max(12,int(height*base_frac)); size=max(size, int(height*.18) if is_title else size); tracking=num(s.get("tracking"),0)
        if effect=="tracking_reveal":tracking+=size*(.06+.12*(1-ease(p))); reveal_count=max(1,min(len(text),int(math.ceil(len(text)*ease(min(1,p/.28)))))); text=text[:reveal_count]
        m=mask_text(text,find_font(s.get("font")),size,tracking);xy=pos(s.get("position"),width,height);
        if s.get("position")=="upper_right": xy=(int(width*.94-m.width/2),xy[1])
        elif s.get("position")=="upper_left": xy=(int(width*.06+m.width/2),xy[1])
        reveal=ease(min(1,p/.28));alpha=int(max(0,min(255,(235 if is_title else 180)*fade*reveal)));col=rgba(s.get("color"),alpha)
        if effect in ("blood_smoke","ink_bloom"):canvas=ink_cloud(canvas,xy,m,rng,ease(p));canvas=droplets(canvas,xy,m,rng,ease(p))
        if effect=="blood_smoke":
            fog=Image.new("RGBA",canvas.size);fd=ImageDraw.Draw(fog,"RGBA")
            for _ in range(9):
                sx=int(rng.choice([rng.uniform(0,width*.18),rng.uniform(width*.82,width)]));sy=int(rng.uniform(0,height));rr=int(rng.uniform(.03,.13)*min(width,height)*(.30+.70*ease(p)));fd.ellipse((sx-rr,sy-rr,sx+rr,sy+rr),fill=(45,0,8,int(rng.uniform(8,23))))
            canvas=Image.alpha_composite(canvas,fog.filter(ImageFilter.GaussianBlur(max(4,width//240))))
        if effect=="ink_bloom":canvas=paste(canvas,colored(m.filter(ImageFilter.GaussianBlur(max(1,int(min(width,height)*.02))),),rgba("#a3001b",100)),xy)
        canvas=paste(canvas,colored(m,col),xy)
        if effect=="glitch":
            g=Image.new("RGBA",canvas.size);g=paste(g,colored(m,rgba("#da1732",int(alpha*.48))), (xy[0]+int(size*.018),xy[1]));g=paste(g,colored(m,rgba("#146491",int(alpha*.3))), (xy[0]-int(size*.015),xy[1]));gd=ImageDraw.Draw(g,"RGBA")
            for _ in range(2):
                yy=int(xy[1]+rng.uniform(-m.height*.35,m.height*.35));gd.rectangle((max(0,int(xy[0]-m.width/2)),yy,min(width,int(xy[0]+m.width/2)),yy+max(1,size//35)),fill=(180,0,20,int(alpha*.35)))
            canvas=Image.alpha_composite(canvas,g)
        arr=np.asarray(canvas).copy();noise=rng.normal(0,2.2,size=(height,width,1));arr[...,:3]=np.clip(arr[...,:3].astype(float)+noise*(arr[...,3:4]/255),0,255).astype(np.uint8);canvas=Image.fromarray(arr,"RGBA")
    return canvas
def settings(project):
    r=project.get("render",{}) if isinstance(project.get("render",{}),dict) else {};return int(r.get("width",project.get("width",DEFAULT_W))),int(r.get("height",project.get("height",DEFAULT_H))),int(r.get("fps",project.get("fps",FPS))),num(r.get("duration",project.get("target_duration",DEFAULT_DURATION)),DEFAULT_DURATION),int(r.get("seed",project.get("seed",DEFAULT_SEED)))
def paths(p):
    o=p.parent/"text"/"overlay";o.mkdir(parents=True,exist_ok=True);return o/"overlay_alpha.mov",o/"alpha_proof.png",o/"overlay_manifest.json"
def ffmpeg():
    p=shutil.which('ffmpeg')
    if p:return p
    for q in (Path('C:/ffmpeg/bin/ffmpeg.exe'),Path('C:/Program Files/ffmpeg/bin/ffmpeg.exe'),Path('C:/ProgramData/chocolatey/bin/ffmpeg.exe')):
        if q.exists():return str(q)
    return 'ffmpeg'
def render(args):
    project,pf=load_project(args.project);cues=load_cues(project,pf);pw,ph,pfps,dur,seed=settings(project);w=int(args.width or pw);h=int(args.height or ph);fps=int(args.fps or pfps or FPS)
    start=max(0,int(round(num(args.start)*fps)));start=int(args.start_frame) if args.start_frame is not None else start;count=int(round(num(args.duration,dur-start/fps)*fps)) if args.duration is not None else int(round(dur*fps))-start;count=int(args.frames or count);count=max(1,count)
    default_movie,proof,manifest=paths(pf);partial=start!=0 or count!=int(round(dur*fps));movie=Path(args.output) if args.output else (default_movie if not partial else default_movie.with_name(f"overlay_alpha_f{start:06d}_{count:06d}.mov"));mp=movie.with_suffix(movie.suffix+".manifest.json") if partial else manifest
    payload={"schema":"white-gloves-overlay-v2","project":str(pf),"project_sha256":sha256_file(pf),"renderer_sha256":sha256_file(Path(__file__).resolve()),"cues_sha256":sha256_bytes(json.dumps(cues,ensure_ascii=False,sort_keys=True).encode()),"width":w,"height":h,"fps":fps,"duration":dur,"seed":seed,"start_frame":start,"frame_count":count,"encoding":{"codec":"prores_ks","profile":"4444","pix_fmt":"yuva444p10le","threads":int(args.threads or 4)}}
    if args.resume and movie.exists() and mp.exists():
        try:
            old=json.loads(mp.read_text(encoding="utf-8"));
            if all(old.get(k)==v for k,v in payload.items() if k!="encoding"):print(json.dumps({"status":"resumed","movie":str(movie),"manifest":str(mp)}));return 0
        except Exception:pass
    cmd=[ffmpeg(),"-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgba","-s",f"{w}x{h}","-r",str(fps),"-i","-","-an","-c:v","prores_ks","-profile:v","4444","-pix_fmt","yuva444p10le","-threads",str(args.threads or 4),str(movie)];proc=subprocess.Popen(cmd,stdin=subprocess.PIPE);proof_img=None
    try:
        for fn in range(start,start+count):
            im=render_frame(cues,fn,w,h,seed)
            if proof_img is None and np.asarray(im)[...,3].max()>80:proof_img=im.copy()
            proc.stdin.write(im.tobytes())
        proc.stdin.close();rc=proc.wait()
    except BrokenPipeError: proc.kill();raise RuntimeError("ffmpeg closed overlay pipe")
    if rc:raise RuntimeError(f"ffmpeg overlay encode failed ({rc})")
    if proof_img is None:proof_img=Image.new("RGBA",(w,h))
    proof_out=proof if not partial else movie.with_name(movie.stem+"_proof.png");proof_img.save(proof_out);payload.update({"movie_sha256":sha256_file(movie),"proof_sha256":sha256_file(proof_out),"movie":str(movie),"proof":str(proof_out)});mp.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps({"status":"rendered","movie":str(movie),"proof":str(proof_out),"manifest":str(mp),"frames":count,"seed":seed},ensure_ascii=False));return 0
def checkerboard(size,cell):
    w,h=size;a=np.zeros((h,w,4),dtype=np.uint8)
    for y in range(0,h,cell):
        for x in range(0,w,cell):a[y:y+cell,x:x+cell,:3]=185 if ((x//cell+y//cell)%2) else 105;a[y:y+cell,x:x+cell,3]=255
    return Image.fromarray(a,"RGBA")
def preview(args):
    p,pf=load_project(args.project);w,h,*_=settings(p);im=render_frame(load_cues(p,pf),int(args.frame),int(args.width or w),int(args.height or h),settings(p)[4]);out=Path(args.output) if args.output else pf.parent/"text"/"overlay"/f"preview_f{args.frame:06d}.png";out.parent.mkdir(parents=True,exist_ok=True);Image.alpha_composite(checkerboard(im.size,max(8,min(im.size)//24)),im).save(out);print(json.dumps({"status":"preview","frame":args.frame,"output":str(out),"alpha_pixels":int(np.asarray(im)[...,3].astype(bool).sum())},ensure_ascii=False));return 0
def media(root,names):
    for n in names:
        p=root/n
        if p.exists():return p
    return None
def compose(args):
    p,pf=load_project(args.project);w,h,*_=settings(p);w=int(args.width or w);h=int(args.height or h);root=pf.parent;overlay=Path(args.overlay) if args.overlay else paths(pf)[0];base=Path(args.base) if args.base else media(root,("base_picture.mp4","video/base_picture.mp4","base/base_picture.mp4","output/base_picture.mp4"));audio=Path(args.audio) if args.audio else media(root,("audio/mix.wav","mix.wav","audio/mix.m4a"))
    if base is None or not base.exists():raise FileNotFoundError("base_picture video is required (use --base)")
    if not overlay.exists():raise FileNotFoundError(f"overlay not found: {overlay}")
    out=Path(args.output) if args.output else root/"output"/"white-gloves-4k-v2.mp4";out.parent.mkdir(parents=True,exist_ok=True);ai=["-i",str(audio)] if audio and audio.exists() else [];f=f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1[base];[1:v]format=rgba[ov];[base][ov]overlay=0:0:format=auto[v]";cmd=[ffmpeg(),"-y","-loglevel","error","-i",str(base),"-i",str(overlay),*ai,"-filter_complex",f,"-map","[v]"]+(["-map","2:a:0","-af","volume=-0.7dB","-c:a","aac","-b:a","192k","-ar","48000","-shortest"] if ai else ["-an"])+["-c:v","libx264","-preset",args.preset,"-crf",str(args.crf),"-pix_fmt","yuv420p","-threads",str(args.threads),"-movflags","+faststart",str(out)];subprocess.run(cmd,check=True);co=None
    if not args.no_canvas:
        co=out.with_name(out.stem+"-canvas.mp4");cw,ch=w,h;f=f"[0:v]scale={cw}:{ch}:force_original_aspect_ratio=decrease,pad={cw}:{ch}:(ow-iw)/2:(oh-ih)/2,setsar=1[base];[1:v]format=rgba,scale={cw}:{ch}[ov];[base][ov]overlay=0:0:format=auto[v]";cc=[ffmpeg(),"-y","-loglevel","error","-i",str(base),"-i",str(overlay),*ai,"-filter_complex",f,"-map","[v]"]+(["-map","2:a:0","-af","volume=-0.7dB","-c:a","aac","-b:a","128k","-ar","48000","-shortest"] if ai else ["-an"])+["-c:v","libx264","-preset","fast","-crf","30","-maxrate","12M","-bufsize","24M","-pix_fmt","yuv420p","-threads",str(args.threads),"-movflags","+faststart",str(co)];subprocess.run(cc,check=True)
    inputs={"project":{"path":str(pf),"sha256":sha256_file(pf)},"base":{"path":str(base.resolve()),"sha256":sha256_file(base)},"overlay":{"path":str(overlay.resolve()),"sha256":sha256_file(overlay)},"composer":{"path":str(Path(__file__).resolve()),"sha256":sha256_file(Path(__file__).resolve())}}
    if audio and audio.exists():inputs["audio"]={"path":str(audio.resolve()),"sha256":sha256_file(audio)}
    manifest={"schema":"white-gloves-v2-final-v1","output":{"path":str(out.resolve()),"sha256":sha256_file(out)},"inputs":inputs,"audio_gain_db":-0.7 if ai else None,"canvas_output":str(co.resolve()) if co else None}
    out.with_name(out.name+".manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":"composed","output":str(out),"canvas_output":str(co) if co else None,"manifest":str(out.with_name(out.name+".manifest.json"))},ensure_ascii=False));return 0
def parser():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest="command",required=True);r=s.add_parser("render-overlay",aliases=["render"]);r.add_argument("--project",required=True);r.add_argument("--width",type=int);r.add_argument("--height",type=int);r.add_argument("--fps",type=int,default=FPS);r.add_argument("--start",type=float,default=0);r.add_argument("--start-frame",type=int);r.add_argument("--duration",type=float);r.add_argument("--frames",type=int);r.add_argument("--output");r.add_argument("--threads",type=int,default=4);r.add_argument("--resume",action="store_true");r.set_defaults(func=render);v=s.add_parser("preview");v.add_argument("--project",required=True);v.add_argument("--frame",type=int,required=True);v.add_argument("--width",type=int);v.add_argument("--height",type=int);v.add_argument("--output");v.set_defaults(func=preview);a=s.add_parser("action");a.add_argument("action",choices=["preview"]);a.add_argument("--project",required=True);a.add_argument("--frame",type=int,required=True);a.add_argument("--width",type=int);a.add_argument("--height",type=int);a.add_argument("--output");a.set_defaults(func=preview);c=s.add_parser("compose");c.add_argument("--project",required=True);c.add_argument("--base");c.add_argument("--overlay");c.add_argument("--audio");c.add_argument("--output");c.add_argument("--width",type=int);c.add_argument("--height",type=int);c.add_argument("--threads",type=int,default=4);c.add_argument("--preset",default="medium");c.add_argument("--crf",type=int,default=18);c.add_argument("--no-canvas",action="store_true");c.set_defaults(func=compose);return p
def main(argv=None):
    try:
        args=parser().parse_args(argv);return args.func(args)
    except KeyboardInterrupt:return 130
    except Exception as e:print(f"error: {e}",file=sys.stderr);return 2
if __name__=="__main__":raise SystemExit(main())






