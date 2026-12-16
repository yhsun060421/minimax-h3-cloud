"""Smoke tests for film_v2_overlay."""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]; SCRIPT=ROOT/"scripts"/"film_v2_overlay.py"; PYTHON=ROOT/".venv"/"Scripts"/"python.exe"
if not PYTHON.exists(): PYTHON=Path(sys.executable)
def _project(tmp_path):
    d=tmp_path/"white-gloves-v2"; (d/"text").mkdir(parents=True,exist_ok=True)
    data={"fps":24,"target_duration":1,"render":{"width":96,"height":64,"fps":24,"duration":1,"seed":99},"text_cues":[{"id":"title","text":"WHITE GLOVES","start_frame":0,"duration_frames":8,"style":{"effect":"blood_smoke","position":"center","scale":.55,"color":"#9d1026"}},{"id":"glitch","text":"RED BLOOD","start_frame":2,"duration_frames":4,"style":{"effect":"glitch","position":"lower_third","scale":.4,"color":"#a40019"}}]}
    f=d/"project.json"; f.write_text(json.dumps(data),encoding="utf-8"); return f
def test_render_frame_is_deterministic_and_has_transparent_corners(tmp_path):
    sys.path.insert(0,str(ROOT/"scripts")); import film_v2_overlay as o
    f=_project(tmp_path); p=json.loads(f.read_text()); a=o.load_cues(p,f); x=np.asarray(o.render_frame(a,3,96,64,99)); y=np.asarray(o.render_frame(a,3,96,64,99)); assert np.array_equal(x,y); assert x[...,3].max()>0; blank=np.asarray(o.render_frame(a,99,96,64,99)); assert blank[0,0,3]==0 and blank[-1,-1,3]==0
def test_render_overlay_smoke_and_resume(tmp_path):
    f=_project(tmp_path); cmd=[str(PYTHON),str(SCRIPT),"render-overlay","--project",str(f),"--width","96","--height","64","--frames","3","--threads","1"]; first=subprocess.run(cmd,capture_output=True,text=True,check=True); r=json.loads(first.stdout.strip().splitlines()[-1]); assert Path(r["movie"]).exists(); assert Path(r["proof"]).exists(); assert Path(r["manifest"]).exists(); assert np.asarray(Image.open(r["proof"]))[...,3].max()>0; resumed=subprocess.run(cmd+["--resume"],capture_output=True,text=True,check=True); assert json.loads(resumed.stdout.strip().splitlines()[-1])["status"]=="resumed"

