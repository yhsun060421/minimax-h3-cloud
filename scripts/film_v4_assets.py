#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse v4素材 handbook asset prompts and generate the referenced V4 asset stills."""
import argparse, hashlib, json, re, sys, time, zipfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hualong_image import generate_image, load_cfg

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
DOCX = ROOT / 'v4素材/最终版-白手套AI资产与24镜提示词.docx'
OUT = ROOT / 'data/film-projects/white-gloves-v4/assets'
MODEL = 'gpt-image-2.6-free'


def doc_lines(path):
    z = zipfile.ZipFile(path)
    root = ET.fromstring(z.read('word/document.xml'))
    out = []
    for p in root.iter(W + 'p'):
        txt = ''.join(t.text or '' for t in p.iter(W + 't')).strip()
        if txt: out.append(txt)
    return out


def parse_assets():
    lines = doc_lines(DOCX)
    assets = []
    limit = next((i for i, l in enumerate(lines) if l == '首帧与视频生成次序'), len(lines))
    for i, l in enumerate(lines[:limit]):
        if re.match(r'^[A-Z]\w+_.*\.png$', l):
            j = i + 1
            meta = []
            while j < limit and (not lines[j] or lines[j].startswith('引用镜号') or lines[j].startswith('参考边界')):
                if lines[j]: meta.append(lines[j])
                j += 1
            prompt = []
            while j < limit:
                if re.match(r'^[A-Z]\w+_.*\.png$', lines[j]) or lines[j] in ('场景资产图提示词', '道具资产图提示词', '连续性与录音顺序'):
                    break
                # stop before the next asset heading (heading line immediately precedes its filename line)
                if j + 1 < limit and re.match(r'^[A-Z]\w+_.*\.png$', lines[j+1]):
                    break
                if lines[j]: prompt.append(lines[j])
                j += 1
            p = ' '.join(prompt)
            refs = list(dict.fromkeys(re.findall(r'@图片\d+＝([^；\s，。]+?\.png)', ' '.join(meta) + ' ' + p)))
            assets.append(dict(filename=l, heading=lines[i-1] if i else '', meta=' '.join(meta), prompt=p, refs=refs))
    return assets



COLD_RULE = (' 全片统一冷色调：低饱和冷蓝、冷青与冷灰阴影，冷白光源，压低暖黄和橙色，减少暖色灯具；'
             '只在血迹与少量霓虹处保留暗红冷色对比；16:9 横屏宽银幕构图，4096x2304，真实悬疑电影实拍质感，无字幕无水印无可读文字。')


def normalize(prompt: str) -> str:
    p = prompt
    p = p.replace('9:16', '16:9').replace('9：16', '16:9').replace('3:4', '16:9').replace('3：4', '16:9')
    p = p.replace('竖屏', '横屏')
    p = p.replace('1080×1920', '3840×2160').replace('2160×3840', '4096×2304').replace('2048×2732', '4096×2304')
    p = p.replace('暖色室内灯', '冷白室内灯与冷青环境光')
    p = p.replace('暖色壁灯', '冷白壁灯与冷青环境光')
    p = p.replace('暖白室内顶灯', '冷白室内顶灯')
    p = p.replace('暖色室内顶灯', '冷白室内顶灯')
    p = p.replace('暖色壁灯加冷色夜光', '冷白壁灯与冷蓝夜光')
    p = p.replace('暖白', '冷白').replace('暖黄', '冷青').replace('暖色', '冷色')
    p = p.replace('白天回忆用柔和自然光', '白天回忆用低饱和冷调自然光')
    p = p.replace('低饱和灰蓝、深灰和少量米白', '低饱和冷蓝、冷青、深灰与冷白')
    p = p.replace('米白长袖针织衫','黑色无袖短款上衣').replace('米白针织衫','黑色无袖短款上衣')
    p = p.replace('深蓝直筒长裤','黑色牛仔短裤').replace('深蓝长裤','黑色牛仔短裤')
    p = p.replace('深色平底鞋','黑色过膝皮质长靴')
    if '整体冷色调' not in p and '全片统一冷色调' not in p:
        p = p + COLD_RULE
    return p

def size_for(prompt):
    return '4096x2304'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--resume', action='store_true')
    ap.add_argument('--only', default='')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    all_assets = parse_assets()
    # Only assets actually referenced by the 24 shots, plus their dependency closure.
    shots = json.loads((ROOT / 'tmp/v4_shots.json').read_text(encoding='utf-8'))
    needed = set()
    for s in shots:
        for m in re.finditer(r'@图片\d+＝([^；\n]+?\.png)', s['eight_blocks']):
            needed.add(m.group(1))
    by_name = {a['filename']: a for a in all_assets}
    changed = True
    while changed:
        changed = False
        for n in list(needed):
            for r in by_name.get(n, {}).get('refs', []):
                if r not in needed:
                    needed.add(r); changed = True
    assets = [a for a in all_assets if a['filename'] in needed]
    # User-supplied heroine face reference overrides the auto-generated wife anchor identity.
    wife_ref_rule = ('严格以用户女主参考图 REF_女主_用户.png 为唯一人物与造型参考（即穿着黑色无袖短款上衣、黑色牛仔短裤、'
                     '黑色过膝皮质长靴、微卷挑染中分长发的参考图）：脸型五官、发型、黑色短裤套装完全按该图；不得换脸、换装或复制多视图拼版。')
    for a in assets:
        if a['filename'] == 'C02_记者妻子_正脸身份锚点_v01.png':
            a['refs'] = ['REF_女主_用户.png']
            a['prompt'] = ('以用户女主参考图 REF_女主_用户.png 为唯一面部与造型身份锚点（黑色无袖短款上衣、黑色牛仔短裤、黑色过膝皮质长靴、'
                           '微卷挑染中分长发的那张参考图）：锁定她的五官、脸型、年龄、发型与气质；不要复制多视图拼版。'
                           '生成单人正脸/头肩角色身份锚点：30岁中国女性调查记者，黑色无袖短款上衣，自然淡妆与真实肤理，中灰无缝背景，'
                           '均匀冷白柔光，单人单视角，无手机无奖杯无血迹无文字，16:9 横屏肖像，整体冷色调。')
        elif a['filename'].startswith('C02_'):
            a['refs'] = list(dict.fromkeys((a.get('refs') or []) + ['REF_女主_用户.png']))
            a['prompt'] = a['prompt'].replace('不要复制参考图的黑色吊带短裤长靴、不要复制多视图拼版。', '') + ' ' + wife_ref_rule
    if args.only:
        allowed = set(args.only.split('|'))
        assets = [a for a in assets if a['filename'] in allowed]
    for a in assets:
        a['prompt'] = normalize(a['prompt'])
    spec_path = OUT / 'spec.json'
    spec_path.write_text(json.dumps(assets, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'assets needed: {len(assets)} (parsed {len(all_assets)})', flush=True)
    manifest_path = OUT / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
    cfg = load_cfg()
    done = set(manifest.keys())
    remaining = [a for a in assets if not (args.resume and a['filename'] in done and (OUT / a['filename']).is_file())]
    # dependency waves
    attempts = 0
    while remaining and attempts < 10:
        attempts += 1
        wave = [a for a in remaining if all(r in done or r not in {x['filename'] for x in assets} for r in a['refs'])]
        if not wave:
            wave = remaining[:1]
        print('wave', attempts, len(wave), [w['filename'][:20] for w in wave], flush=True)
        def one(a):
            out = OUT / a['filename']
            refs = [str(OUT / r) for r in a['refs'] if (OUT / r).is_file()]
            res = generate_image(prompt=a['prompt'], output=str(out), model=MODEL, size=size_for(a['prompt']), refs=refs or None, cfg=cfg)
            return a['filename'], res, refs
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = [ex.submit(one, a) for a in wave]
            for fut in as_completed(futs):
                try:
                    name, res, refs = fut.result()
                    manifest[name] = dict(input_prompt_sha256=hashlib.sha256(by_name[name]['prompt'].encode()).hexdigest(), refs=by_name[name]['refs'], output=res)
                    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                    done.add(name)
                    print('[ok]', name, res['bytes'], res['elapsed'], 'refs', len(refs), flush=True)
                except Exception as e:
                    print('[fail]', e, flush=True)
        remaining = [a for a in assets if a['filename'] not in done and (not args.resume or not (OUT / a['filename']).is_file())]
    print('done assets', len(done), '/', len(assets), flush=True)


if __name__ == '__main__':
    main()
