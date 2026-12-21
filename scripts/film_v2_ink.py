"""White Gloves: frame-addressable, straight-alpha GPU titles and optical effects."""
import argparse
import json
import math
import subprocess
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from film_v2_overlay import load_project, load_cues, settings, cue_frames, ffmpeg, sha256_file

ROOT = Path(__file__).resolve().parents[1]
SHADER = Path(__file__).with_suffix('.frag')
FONTS = [ROOT / 'assets/fonts' / (s + '-Regular.ttf') for s in ('MaShanZheng', 'ZhiMangXing')]
# Font, optical centre (top-left origin), em height, tracking, colour/reveal family.
# Positions are art-directed against the clean picture, not the old title track.
EMPHASIS = {'t01':'痕迹','t02':'寻找','t03':'善意','t04':'伪装','t05':'谁','t06':'不多','t07':'寻找','t08':'抹去','t09':'手','t10':'罪','t11':'疯了','t12':'安静','t13':'手套','t14':'痕迹'}
ART = {
    't01': (0, .435, .775, .094, .045, 0), 't02': (1, .499, .775, .103, .015, 1),
    't03': (0, .24, .80, .112, .040, 0), 't04': (1, .245, .795, .12, .022, 2),
    't05': (1, .762, .765, .13, .020, 1), 't06': (0, .20, .16, .105, .050, 0),
    't07': (1, .734, .205, .145, .060, 1), 't08': (0, .77, .20, .15, .090, 2),
    't09': (1, .24, .80, .125, .040, 0), 't10': (1, .500, .765, .15, .060, 3),
    't11': (0, .705, .765, .092, .035, 2), 't12': (0, .73, .16, .112, .120, 0),
    't13': (0, .73, .418, .211, .045, 4), 't14': (0, .73, .88, .064, .10, 0),
}

def make_plate(cue, w, h):
    art = cue.get('art')
    if not (isinstance(art, (list, tuple)) and len(art) == 6):
        art = ART[cue['id']]
    font_id, x, y, size, tracking, look = art
    # Rasterize at double resolution; preserve the 4K canvas safe margin.
    w, h = 2*w, 2*h
    em = round(h * size * (1.23 if cue['id'] in ('t13','t14') else 1.13))
    text = cue['text']
    emphasis = cue.get('emphasis') if isinstance(cue.get('emphasis'), str) else EMPHASIS.get(cue['id'], '')
    weights = [.57 if c in '，。？！' else (1.22 if c in emphasis else 1) for c in text]
    width = round(em * (sum(weights) + tracking*(len(text)-1)))
    if width + em > w*.90:
        em = int(em * (w*.90)/(width+em))
        weights = [.57 if c in '，。？！' else (1.22 if c in emphasis else 1) for c in text]
        width = round(em * (sum(weights) + tracking*(len(text)-1)))
    # R: brush mask, G: accented phrase, B: soft underprint, A: wet runoff distances.
    mask = Image.new('L', (width + em, 2*em))
    accent = Image.new('L', mask.size)
    cursor = em*.5
    regular = ImageFont.truetype(str(FONTS[font_id]), em)
    featured = ImageFont.truetype(str(FONTS[1-font_id]), round(em*1.22))
    for j, ch in enumerate(text):
        emph = ch in emphasis
        char_font = featured if emph else regular
        box = char_font.getbbox(ch)
        cy = em * (1.22 if ch in '，。' else 1 + .024*math.sin(j*4.1))
        xy = (round(cursor + (weights[j]*em-box[2]-box[0])/2), round(cy-(box[3]+box[1])/2))
        ink = ImageDraw.Draw(mask)
        ink.text(xy, ch, font=char_font, fill=255, stroke_width=max(1,int(em*(.012 if emph else .004))) )
        if emph:
            ImageDraw.Draw(accent).text(xy, ch, font=char_font, fill=255, stroke_width=max(1,int(em*.012)))
        cursor += em*(weights[j]+tracking)
    soft = mask.filter(ImageFilter.GaussianBlur(em*.069))
    drip = np.zeros(mask.size[::-1], np.uint8)
    rng = np.random.default_rng(cue['seed'])
    src = np.asarray(mask)
    for col in rng.integers(0, mask.width, size=len(text)*8):
        rows = np.where(src[:, col] > 190)[0]
        if not len(rows):
            continue
        bottom = rows[-1]
        length = min(mask.height-bottom, int(em*rng.uniform(.05, .49)))
        radius = max(1, int(em*rng.uniform(.001, .006)))
        if length:
            drip[bottom:bottom+length, col-radius:col+radius] = np.linspace(255, 1, length)[:,None]
    rgba = Image.merge('RGBA', (mask, accent, soft, Image.fromarray(drip)))
    pw=mask.width/w
    margin = .002 if cue['id']=='t13' else .015  # title plate has wide transparent side bearings
    x=max(pw*.5+margin,min(x,1-pw*.5-margin))
    rh=mask.height/h
    y=max(rh*.5+.012,min(y,1-rh*.5-.012))
    rect = (x-pw*.5, 1-y-rh*.5, pw, rh)
    # Channels are independent mattes, NOT premultiplied RGBA.
    sz = (mask.width//2,mask.height//2)
    return Image.merge('RGBA', [ch.resize(sz, Image.Resampling.LANCZOS) for ch in rgba.split()]), rect, look


class Renderer:
    def __init__(self, p, pf, w, h):
        self.w, self.h = w, h
        _, _, self.fps, self.duration, seed = settings(p)
        self.cues = load_cues(p, pf)
        self.bridges = [(u['start'],u['end']) for u in p['timeline']['units'] if u['kind']=='bridge']
        self.ctx = ctx = moderngl.create_standalone_context(require=330)
        self.prog = ctx.program(vertex_shader='''#version 330
            void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
                        gl_Position=vec4(p*2.-1.,0.,1.);}''', fragment_shader=SHADER.read_text(encoding='utf8'))
        self.vao = ctx.vertex_array(self.prog, [])
        self.fbo = ctx.simple_framebuffer((w,h), components=4)
        self.fbo.use()
        self.prog['resolution'].value = (w,h)
        self.prog['seed'].value = float(seed % 997)
        self.plates = []
        for cue in self.cues:
            plate, rect, look = make_plate(cue,w,h)
            tex = ctx.texture(plate.size,4,plate.tobytes())
            tex.repeat_x = tex.repeat_y = False
            self.plates.append((*cue_frames(cue), tex, rect, look))
        self.prog['a'].value, self.prog['b'].value = 0,1

    def draw(self, frame):
        # Keep global seconds, local [0,1] progress and inter-shot phase distinct.
        sec = frame/self.fps
        self.prog['sec'].value = sec
        self.prog['bridge'].value = next(((sec-s)/(e-s) for s,e in self.bridges if s<=sec<e), -1.)
        active = [v for v in self.plates if v[0]<=frame<v[1]]
        if len(active)>2:
            raise ValueError('at most two coincident text cues supported')
        for i,slot in enumerate(('A','B')):
            if i < len(active):
                start,end,tex,rect,look = active[i]
                tex.use(i)
                self.prog['box'+slot].value = rect
                self.prog['cue'+slot].value = ((frame-start)/max(1,end-start-1),look)
            else:
                self.prog['cue'+slot].value = (-1.,0.)
        self.vao.render(vertices=3)
        # Fragment mapping flips the frame in the shader: no full-size CPU copy.
        return self.fbo.read(components=4,alignment=1)


def render(args):
    p,pf = load_project(args.project)
    root = pf.parent
    w,h,fps,dur,_ = settings(p)
    start = args.start_frame
    end = start+args.frames if args.frames is not None else round(dur*fps)
    if not 0 <= start < end <= round(dur*fps):
        raise ValueError('invalid frame range')
    if (start or end != round(dur*fps)) and not args.output:
        raise ValueError('use --output for a test range')
    out = Path(args.output) if args.output else root/'text/overlay/overlay_ink_v3_hero.mov'
    out.parent.mkdir(exist_ok=True,parents=True)
    tmp = out.with_suffix('.partial.mov')
    renderer = Renderer(p,pf,w,h)
    cmd = [ffmpeg(),'-v','error','-y','-f','rawvideo','-pix_fmt','rgba','-s',f'{w}x{h}',
           '-r',str(fps),'-i','-','-vf','format=yuva444p10le',
           '-c:v','prores_ks','-profile:v','4444','-alpha_bits','16','-threads','10',
           '-colorspace','bt709','-an',str(tmp)]
    print(renderer.ctx.info['GL_RENDERER'], w,h,flush=True)
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
        try:
            for frame in range(start,end):
                enc.stdin.write(renderer.draw(frame))
                if (frame-start+1)%120 == 0:
                    print(f'ink: {frame-start+1}/{end-start}',flush=True)
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError('ProRes encoder failed')
        except BaseException:
            enc.kill()
            raise
    tmp.replace(out)
    manifest = dict(schema='ink-v3-hero', width=w,height=h,fps=fps,start_frame=start,frame_count=end-start,
                    cues=len(renderer.cues),overlay_sha256=sha256_file(out),
                    dependencies={f.name:sha256_file(f) for f in [pf, Path(__file__), SHADER, *FONTS,root/'text/text_cues.json',root/'output/base_picture.mp4',root/'audio/mix.wav'] if f.exists()})
    out.with_suffix('.mov.manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print('rendered',out,flush=True)


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--project',default='white-gloves-v2')
    ap.add_argument('--output')
    ap.add_argument('--start-frame',type=int,default=0)
    ap.add_argument('--frames',type=int)
    render(ap.parse_args())
