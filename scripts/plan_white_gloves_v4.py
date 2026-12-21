#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Author V4 first-person vertical White Gloves trailer from v4素材 docx handbooks."""
import hashlib, json, re, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'data/film-projects/white-gloves-v4'
ASSETS_DOC = ROOT / 'v4素材/最终版-白手套AI资产与24镜提示词.docx'
SCRIPT_DOC = ROOT / 'v4素材/最终版-白手套_剧本与24镜分镜表(1).docx'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
# 2026-12-17 用户要求：不要生硬压到 1/2，先压缩到 2/3，并同步重写提示词。
# 24 镜由旧版 208s 压缩为约 2/3（约 136s），23 段真实首尾帧桥段保持 H3 最短 2s（46s），全片约 182s。
# 对白/动作/提示词按新时长重新编排；涉及手机的画面必须保持熄屏全黑，女主必须按用户参考图（黑色短裤造型）。
FAST = True
SCALE = 1.75
FAST_DURATIONS = {
    'G01': 5, 'G02': 5, 'G03': 5, 'G04': 5, 'G05': 6, 'G06': 5,
    'G07': 7, 'G08': 8, 'G09': 5, 'G10': 3, 'G11': 2, 'G12': 3,
    'G13': 7, 'G14': 6, 'G15': 6, 'G16': 8, 'G17': 8, 'G18': 7,
    'G19': 8, 'G20': 6, 'G21': 5, 'G22': 6, 'G23': 7, 'G24': 6,
}
G18_CHUNK_OFFSETS = [1.8, 4.3]
FPS = 24
BRIDGE_DUR = 2.0
BRIDGE_GEN = 2.084
WIFE_SHOT_IDS = ('G01', 'G02', 'G03', 'G13', 'G19', 'G20')
PHONE_SHOT_IDS = ('G07', 'G08', 'G16', 'G17', 'G18', 'G19', 'G22')
NO_PHONE_RULE = ('全片无手机规则：本片任何镜头、任何人物都不得出现手机、不得手持或举起手机、不得出现黑屏手机、'
                 '不得出现手机屏幕亮光或界面，也不得出现用手机拍摄的第一人称画面；手机完全不入画，录音与回放只通过后期音轨和人物反应表现。')
PHONE_RULE = NO_PHONE_RULE
NO_PHONE_FIRST_PROMPTS = {
    'G07': '16:9，林默第一视角俯看客厅沙发前沿下的冷色地面，戴白乳胶手套的左手空着停在画面下方，手中不拿手机，画面不出现手机；远处茶几与客厅空间继承场景母图。',
    'G08': '16:9，林默第一视角近看自己空着的白手套双手，位于客厅地面上方，右手握黑色触控笔但不对着任何手机，左手空着；背景虚化的工具箱与茶几，画面不出现手机、屏幕或波形。',
    'G17': '16:9，林默第一视角近看空着的白手套双手，右手握黑色触控笔停在掌心上方，左手空着，不拿手机；客厅冷色地面与虚化工具箱在背景，画面无手机无屏幕。',
    'G18': '16:9，林默第一视角更紧构图看空着的白手套双手，右手拇指按在左手掌心，左手空着；画面无手机、无屏幕、无波形，仅冷色地面和虚化工具箱。',
    'G19': '16:9，林默第一视角，从茶几南侧看站在沙发前的妻子，黑色无袖短款上衣、黑色牛仔短裤、黑色过膝皮质长靴，双手空着垂在身体两侧，不拿手机，左无名指婚戒固定；客厅冷色夜景，无手机入画。',
    'G22': '16:9，林默第一视角俯看下方敞开的银色工具箱与一只空透明物证袋，白手套左手空着停在箱沿旁，右手握黑色触控笔停在箱沿上方，不出现手机或屏幕，画面不增加新物件。',
}
WIFE_RULE = ('女主（妻子）必须严格以用户上传的女主参考图 REF_女主_用户.png（黑色无袖短款上衣、黑色牛仔短裤、黑色过膝皮质长靴、'
             '微卷挑染中分长发）为唯一人物与造型参考：脸型五官、发型与黑色短裤套装完全按该图，不得换成其他人物或服装。')


def doc_lines(path):
    z = zipfile.ZipFile(path)
    root = ET.fromstring(z.read('word/document.xml'))
    out = []
    for p in root.iter(W + 'p'):
        t = ''.join(x.text or '' for x in p.iter(W + 't')).strip()
        if t: out.append(t)
    return out


def parse_script():
    lines = doc_lines(SCRIPT_DOC)
    script_end = next((i for i, l in enumerate(lines) if l.startswith('24镜分镜表')), len(lines))
    idx = []
    for i, l in enumerate(lines[:script_end]):
        m = re.match(r'^(G\d\d)\s+(\d\d:\d\d)[–-](\d\d:\d\d)\s+(.+)$', l)
        if m: idx.append((i, m.group(1), m.group(2), m.group(3), m.group(4)))
    out = {}
    for k, (i, sid, st, en, title) in enumerate(idx):
        j = idx[k+1][0] if k+1 < len(idx) else script_end
        sec = lines[i+1:j]
        sound = ''
        dialogues = []
        for l in sec:
            if l.startswith('声音'): sound = l[2:].strip()
            elif re.match(r'^(林默|妻子|老奶奶|警察)[^：]{0,8}：', l) and not l.startswith('林默主观'):
                dialogues.append(l)
        out[sid] = dict(title=title, start=st, end=en, sound=sound, dialogues=dialogues)
    return out


def parse_shots():
    lines = doc_lines(ASSETS_DOC)
    idx = []
    in_shots = False
    for i, l in enumerate(lines):
        if l == '首帧与视频生成次序': in_shots = True; continue
        if not in_shots: continue
        m = re.match(r'^(G\d\d)\s+(.+)$', l.strip())
        if m: idx.append((i, m.group(1), m.group(2)))
    shots = []
    for k, (a, sid, title) in enumerate(idx):
        b = idx[k+1][0] if k+1 < len(idx) else len(lines)
        sec = lines[a:b]
        meta = next((x for x in sec[1:4] if re.search(r'\d+秒', x)), '')
        m = re.search(r'(\d\d:\d\d)[–-](\d\d:\d\d)\s+(\d+)秒\s*(.*)', meta)
        if not m: raise RuntimeError(f'metadata missing for {sid}: {sec[:4]}')
        st, en, dur, tag = m.group(1), m.group(2), int(m.group(3)), m.group(4).strip()
        fi = sec.index('首帧图提示词')
        vi = sec.index('八区块视频提示词')
        first_prompt = ' '.join(x.strip() for x in sec[fi+1:vi] if x.strip())
        eight = '\n'.join(sec[vi+1:]).strip()
        cut = eight.find('试镜与交付验收')
        if cut >= 0: eight = eight[:cut].strip()
        shots.append(dict(id=sid, title=title, start=st, end=en, duration=dur, tag=tag,
                          first_prompt=first_prompt, eight_blocks=eight))
    if len(shots) != 24: raise RuntimeError(f'expected 24 shots, got {len(shots)}')
    return shots


def sections_of(eight):
    parts = {}
    for m in re.finditer(r'【([^】]+)】\s*(.*?)(?=\n?【[^】]+】|\Z)', eight, re.S):
        parts[m.group(1).strip()] = m.group(2).strip()
    return parts


def scale_times(text, factor):
    def rng(m):
        a, b = float(m.group(1)) * factor, float(m.group(2)) * factor
        return f'{a:.1f}–{b:.1f}秒'
    text = re.sub(r'(\d+(?:\.\d+)?)\s*[–-]\s*(\d+(?:\.\d+)?)\s*秒', rng, text)
    text = re.sub(r'第\s*(\d+(?:\.\d+)?)\s*秒', lambda m: f'第{max(1, round(float(m.group(1))*factor))}秒', text)
    return text


NO_PHONE_FIXES = [
    ('右手拿镊子、触控笔和奖杯，左手拿手机；', '右手按本镜动作需要使用镊子、触控笔或奖杯，左手空着不拿手机；'),
    ('手机在沙发前沿下，屏幕朝上但完全熄屏全黑、无任何亮光。', '沙发前沿下的地面保持冷色暗部，画面不出现手机。'),
    ('手机在沙发前沿下、屏幕朝上，仍亮着录音页。', '沙发前沿下的地面保持冷色暗部，画面不出现手机。'),
    ('手机在沙发前沿下、屏幕朝上，仍亮着录音页', '沙发前沿下的地面保持冷色暗部，画面不出现手机'),
    ('回放页已停在开头，左手持机，右手握黑色触控笔，笔尖靠近播放键。', '双手空着位于地面上方，右手握黑色触控笔，左手不拿手机；画面不出现手机。'),
    ('同一录音停在开头，手机未锁，回放界面与G08一致。', '双手空着位于地面上方，左手不拿手机；画面不出现手机。'),
    ('同一录音持续播放，手机未移动。', '同一录音持续播放，双手保持静止；画面不出现手机。'),
    ('录音已播完，手机显示待确认的本地条目移除状态，空袋在箱内。', '录音已播完，双手空着，空袋在箱内。'),
    ('手机稳在左手，未出现解锁或亮屏操作。', '左手空着，画面不出现手机。'),
    ('65mm，主观近看左手手机。', '65mm，主观近看空着的白手套双手。'),
    ('85mm，较G17切更紧的屏幕构图，再向前推约5厘米。', '85mm，较G17切更紧的空手特写构图，再向前推约5厘米。'),
    ('85mm，较G17切更紧的熄屏手机特写构图，再向前推约5厘米。', '85mm，较G17切更紧的空手特写构图，再向前推约5厘米。'),
    ('65mm，主观俯看左手手机与下方工具箱。', '65mm，主观俯看空着的双手与下方工具箱。'),
    ('妻子在沙发与茶几之间站立，左手持手机，林默双手裸露。', '妻子在沙发与茶几之间站立，双手空着，林默双手裸露；画面不出现手机。'),
    ('手机界面、奖杯铭牌及片名统一后期制作', '奖杯铭牌及片名统一后期制作'),
    ('手机屏幕全程熄屏全黑、无界面，', ''),
    ('手机屏幕全程熄屏全黑无界面，', ''),
    ('手机屏幕全程熄屏全黑、无界面', ''),
    ('手机屏幕全程熄屏全黑无界面', ''),
    ('手机屏幕全程熄屏全黑', ''),
    ('手机位置与客厅地面母图一致。', '客厅地面与场景母图一致。'),
    ('左手白手套准备捡起', '白手套左手空着停在画面下方'),
    ('屏幕亮着深灰录音页底图', '画面无手机无屏幕'),
    ('屏幕始终未锁。', '画面不出现手机。'),
    ('未出现解锁或亮屏操作。', '画面不出现手机。'),
    ('省略收手机、合箱和下楼', '省略合箱和下楼'),
    ('不拍屏幕外不存在的人像', '不拍画面外不存在的人像'),
    ('G18切更紧的熄屏手机特写构图', 'G18切更紧的空手特写构图'),
    ('G18切更紧的屏幕构图', 'G18切更紧的空手特写构图'),
    ('G07到G08省略停止并保存录音的界面动作；手机始终熄屏不亮屏。', 'G07到G08省略保存录音的界面动作；画面不出现手机。'),
    ('手机本地列表不再显示该条目，空袋仍在下方可见。', '空透明物证袋仍在下方可见，双手空着。'),
    ('手机壳轻擦地面', '白手套轻擦地面'),
    ('随后极轻手机落地声', '随后极轻布料落地声'),
    ('只有一次触屏轻响', '只有一次指尖轻响'),
    ('全部界面后期合成，不直接作为首帧', '手机不入画，不直接作为首帧'),
    ('手机显示待确认的本地条目移除状态', '画面不出现手机'),
    ('手机未锁', '画面不出现手机'),
    ('回放页已停在开头', '画面'),
    ('回放页', '画面'),
    ('回放界面', '画面'),
    ('手机屏幕反光', '冷色地面反光'),
    ('屏幕朝向林默', '双手空着面对林默'),
    ('屏幕保持朝向眼睛', ''),
    ('手机屏幕', '画面'),
    ('手机界面', '画面'),
]


def apply_phone_fix(text):
    p = text or ''
    for a, b in NO_PHONE_FIXES:
        p = p.replace(a, b)
    return p


PHONE_ACTION_REWRITE = {
    'G07': '0.0–1.0秒：客厅沙发前沿下的冷色地面保持暗调，画面不出现手机。1.0–6.0秒：戴白乳胶手套的左手伸向沙发前沿下方试探、停住再缓缓收回，手中始终空着，不拿手机。6.0–7.0秒：左手收回到画面下方，手指微微收紧；后期录音底噪渐入作为声音暗示。',
    'G08': '0.0–1.0秒：白手套双手停在地面上方，手中空着，画面不出现手机。1.0–4.5秒：右手两指轻点左手掌心一下后收回，用动作暗示启动录音；不出现任何手机、屏幕或设备。4.5–8.0秒：双手保持静止，后期音轨开始播放同一段录音，画面无手机无屏幕。',
    'G17': '0.0–1.0秒：白手套双手悬在画面下方，手中空着，画面不出现手机。1.0–4.2秒：右手两指轻叩左手掌心一次后停顿，左手保持稳定；没有手机。4.2–7.4秒：双手保持静止，后期音轨继续同一录音。7.4–8.0秒：下一句尚未出现，手部不动，画面无手机。',
    'G18': '0.0–1.8秒：白手套双手保持静止、空手，画面不出现手机。1.8–3.9秒：后期音轨播放林默“我是你丈夫”，句后留停顿，手指微微收紧，画面不出现手机或屏幕。3.9–4.3秒：拇指在掌心停住。4.3–6.5秒：后期音轨播放同一男声“你敢举报我”，脸不入画，身份通过同一后期声线确认，画面无手机无屏幕。6.5–7.0秒：双手保持静止。',
    'G19': '0.0–1.0秒：妻子在沙发与茶几之间站立，双手空着垂在身侧，不拿手机；林默双手裸露。1.0–6.8秒：妻子抬起右手到胸前、身体微微前倾，目光直视林默，空手对峙；无手机入画。6.8–8.0秒：妻子双手仍在身侧/身前，平视镜头，画面无手机。',
    'G22': '0.0–0.8秒：左手在工具箱上方空着，手中无手机，画面不出现手机。0.8–4.2秒：右手食指在箱沿上方轻点一次后停住，用动作暗示确认操作；不出现手机、屏幕或设备。4.2–6.0秒：空透明物证袋仍在工具箱内，双手空着。',
}
SPECIAL_CLEAN_PROMPTS = {
    'G15': (
        'integrated_multimodal_description: 16:9横屏，24fps，6秒一条连续主观镜头；机位为林默第一人称站姿眼位，固定50mm中景，从室内朝窗外看。'
        '整体冷色调：冷蓝冷青阴影、冷白光源、低饱和，压低黄橙与高饱和色；真实悬疑电影实拍质感。画面主体是面前带雨水的玻璃窗与窗台，'
        '窗外街对面固定灯牌在雨玻璃后形成红蓝反光，红蓝微光落在窗台和室内暗部。0.0–1.2秒保持窗景稳定；1.2–4.8秒视线只做一次轻微对焦移动，'
        '从窗台反光转向街对面灯牌；4.8–6.0秒灯牌固定原处、红蓝光来源清楚，画面稳定。全程单一连续镜头，固定在同一个窗前空间，'
        '不切镜、不切换场景、不拉近到其他物体、不新增人物或车辆；不出现任何可读文字、字幕、水印、标志或叠加图形。no on-screen text, no captions, no subtitles, no logos, no watermarks.'
        '\n\noverall_soundscape: Diegetic non-verbal ambience only: steady rain against glass, faint wind and room tone, no dialogue, no speech.'
        '\n\nnon_diegetic_music: N/A - no background music, no score, no violin, no instruments, no sung voices.'
    ),
    'G17': (
        'integrated_multimodal_description: 16:9横屏，24fps，8秒一条连续主观镜头；机位为林默第一人称俯视眼位，65mm特写，画面只有自己空着的白手套双手，'
        '位于室内冷色地面上方，右手握一支黑色触控笔停在左掌上方，左手空着；背景是虚化的地面和工具箱边缘。整体冷色调：冷蓝冷青阴影、冷白光源、低饱和，'
        '压低黄橙与高饱和色；真实悬疑电影实拍质感。0.0–1.0秒双手稳定在画面下方；1.0–4.2秒右手两指轻叩左掌一次后停顿，左手保持稳定；'
        '4.2–7.4秒双手保持静止，无任何额外动作；7.4–8.0秒手部不动。单一连续镜头，手部始终空着，不出现任何手持设备、显示设备或额外道具，'
        '不切镜、不切换场景、不拉远到房间、不新增人物；不出现可读文字、字幕、水印、标志或叠加图形。no on-screen text, no captions, no subtitles, no logos, no watermarks.'
        '\n\noverall_soundscape: Diegetic non-verbal ambience only: quiet room tone and soft breathing, no dialogue, no speech.'
        '\n\nnon_diegetic_music: N/A - no background music, no score, no violin, no instruments, no sung voices.'
    ),
    'G18': (
        'integrated_multimodal_description: 16:9横屏，24fps，7秒一条连续主观镜头；机位为林默第一人称俯视眼位，85mm更紧特写，画面只有自己空着的白手套双手，'
        '位于室内冷色地面上方，右手拇指按在左手掌心，左手空着；背景只有冷色地面与虚化工具箱边缘。整体冷色调：冷蓝冷青阴影、冷白光源、低饱和，'
        '压低黄橙与高饱和色；真实悬疑电影实拍质感。0.0–1.8秒双手保持静止、空手；1.8–3.9秒手指微微收紧后停住；3.9–4.3秒拇指在掌心停住；'
        '4.3–6.5秒双手保持静止；6.5–7.0秒手部不动。单一连续镜头，手部始终空着，不出现任何手持设备、显示设备或额外道具，'
        '不切镜、不切换场景、不拉远到房间、不新增人物；不出现可读文字、字幕、水印、标志或叠加图形。no on-screen text, no captions, no subtitles, no logos, no watermarks.'
        '\n\noverall_soundscape: Diegetic non-verbal ambience only: quiet room tone and soft breathing, no dialogue, no speech.'
        '\n\nnon_diegetic_music: N/A - no background music, no score, no violin, no instruments, no sung voices.'
    ),
    'G19': (
        'integrated_multimodal_description: 16:9横屏，24fps，8秒一条连续主观镜头；机位为林默第一人称站姿眼位，35mm中近景，从茶几南侧看站在沙发前的妻子。'
        '妻子严格按用户女主参考图 REF_女主_用户.png：黑色无袖短款上衣、黑色牛仔短裤、黑色过膝皮质长靴、微卷挑染中分长发，脸型五官与发型一致，左无名指戴婚戒。'
        '整体冷色调：冷蓝冷青阴影、冷白光源、低饱和，压低黄橙与高饱和色；真实悬疑电影实拍质感；室内冷白灯与冷青环境光，窗外微弱红蓝霓虹。'
        '0.0–1.0秒妻子站在沙发与茶几之间，双手空着垂在身侧；1.0–6.8秒她将右手抬到胸前、身体微微前倾，空手与林默对峙，目光直视镜头；'
        '6.8–8.0秒右手停在身前、左手在身侧，平视镜头，姿态稳定。单一连续镜头固定在室内同一空间，不切镜、不切换场景；'
        '妻子双手始终空着，不出现任何手持设备、显示设备或额外道具；不新增其他人，不出现可读文字、字幕、水印、标志或叠加图形。no on-screen text, no captions, no subtitles, no logos, no watermarks.'
        '\n\noverall_soundscape: Diegetic non-verbal ambience only: quiet living-room room tone and soft breathing, no dialogue, no speech.'
        '\n\nnon_diegetic_music: N/A - no background music, no score, no violin, no instruments, no sung voices.'
    ),
    'G22': (
        'integrated_multimodal_description: 16:9横屏，24fps，6秒一条连续主观镜头；机位为林默第一人称俯视眼位，65mm特写，画面俯看下方敞开的银色工具箱与一只空透明物证袋；'
        '白手套左手空着停在箱沿旁，右手握黑色触控笔停在箱沿上方，箱内只有空物证袋与托盘，不出现任何手持设备或显示设备。整体冷色调：冷蓝冷青阴影、冷白光源、低饱和，'
        '压低黄橙与高饱和色；真实悬疑电影实拍质感。0.0–0.8秒双手稳定；0.8–4.0秒右手食指在箱沿上方轻点一次后停住，左手不动；'
        '4.0–6.0秒空袋仍在工具箱内，双手保持原位。单一连续镜头固定在同一个工具箱空间，不切镜、不拉远到房间、不切换场景；'
        '无额外道具、无显示设备、无可读文字、字幕、水印、标志或叠加图形。no on-screen text, no captions, no subtitles, no logos, no watermarks.'
        '\n\noverall_soundscape: Diegetic non-verbal ambience only: soft box latch/room tone, no dialogue, no speech.'
        '\n\nnon_diegetic_music: N/A - no background music, no score, no violin, no instruments, no sung voices.'
    ),
}


PHONE_HANDOFF_OVERRIDE = {
    'G07': '左手收回停在画面下方，手中空着，画面不出现手机；后期录音底噪渐入。',
    'G08': '双手空着停在地面上方，后期录音开始播放，尚未听到后面的对话。',
    'G17': '双手保持静止，录音继续由后期音轨呈现，下一人尚未说话。',
    'G18': '“你敢举报我”结束，双手仍在画面下方空着，画面未揭示新的视点。',
    'G19': '妻子双手空着停在身侧与身前，平视镜头，画面不出现手机。',
    'G22': '空透明物证袋仍在下方可见，双手空着，画面不出现手机。',
}


def rewrite_action_v4(sid, moving, orig_dur, dur):
    """把分镜动作改写为新时长的紧凑节拍（非机械慢放；全片手机不入画、不手持手机）。"""
    if sid in PHONE_ACTION_REWRITE:
        body = PHONE_ACTION_REWRITE[sid]
    else:
        pat = re.compile(r'(\d+(?:\.\d+)?)\s*[–-]\s*(\d+(?:\.\d+)?)\s*秒\s*[：:]\s*')
        ms = list(pat.finditer(moving))
        if not ms:
            body = apply_phone_fix(cold_fix(moving, append_rule=False))
        else:
            beats = []
            for idx, m in enumerate(ms):
                end = ms[idx + 1].start() if idx + 1 < len(ms) else len(moving)
                beats.append((float(m.group(1)), float(m.group(2)), moving[m.end():end].strip()))
            span = beats[-1][1] or float(orig_dur)
            out, prev = [], 0.0
            n = len(beats)
            for idx, (_, ob, desc) in enumerate(beats):
                if idx == n - 1:
                    nb = float(dur)
                else:
                    nb = round(dur * ob / span, 1)
                    nb = max(nb, round(prev + 0.3, 1))
                    nb = min(nb, round(dur - 0.3 * (n - idx - 1), 1))
                desc = desc.strip('。 ')
                desc = apply_phone_fix(cold_fix(desc, append_rule=False))
                desc = desc.replace('抓痕清楚停留约1秒', '抓痕清楚停留约1.3秒')
                out.append(f'{prev:.1f}–{nb:.1f}秒：{desc}。')
                prev = nb
            body = ''.join(out)
    prefix = (f'【2/3 快节奏重写｜本镜 {dur} 秒】原分镜动作按 2/3 节奏重新编排：去掉多余停顿与拖沓，'
              '动作起落更早、转接更利落，但因果、道具状态和空间连续保留；禁止用慢动作、静止拖时或重复动作补时，'
              '所有动作需在最后0.3秒前完成并稳定到交接状态。')
    return prefix + ' ' + body


def extract_dialogue_label(line):
    label, text = line.split('：', 1)
    text = text.strip().replace('ta的', '他的')
    return label.strip(), text


COLD_RULE = ('全片统一冷色调：低饱和冷蓝、冷青与冷灰阴影，冷白光源，压低黄橙与高饱和色；仅血迹与少量霓虹保留暗红冷色对比；'
             '16:9 横屏宽银幕构图，3840×2160 输出，真实悬疑电影实拍质感。')


def cold_fix(text, append_rule=True):
    p = text
    p = p.replace('9:16', '16:9').replace('9：16', '16:9').replace('3:4', '16:9').replace('3：4', '16:9')
    p = p.replace('竖屏', '横屏')
    p = p.replace('1080×1920', '3840×2160').replace('2160×3840', '4096×2304').replace('2048×2732', '4096×2304')
    p = p.replace('暖色室内灯', '冷白室内灯与冷青环境光')
    p = p.replace('暖色壁灯', '冷白壁灯与冷青环境光')
    p = p.replace('暖白室内顶灯', '冷白室内顶灯')
    p = p.replace('暖色室内顶灯', '冷白室内顶灯')
    p = p.replace('暖白', '冷白').replace('暖黄', '冷青').replace('暖色', '冷色')
    p = p.replace('白天回忆用柔和自然光', '白天回忆用低饱和冷调自然光')
    p = p.replace('低饱和灰蓝、深灰和少量米白', '低饱和冷蓝、冷青、深灰与冷白')
    p = p.replace('米白长袖针织衫','黑色无袖短款上衣').replace('米白针织衫','黑色无袖短款上衣')
    p = p.replace('深蓝直筒长裤','黑色牛仔短裤').replace('深蓝长裤','黑色牛仔短裤')
    p = p.replace('深色平底鞋','黑色过膝皮质长靴')
    if '黑色牛仔短裤' in p and '黑色过膝皮质长靴' not in p:
        p = p.replace('黑色牛仔短裤','黑色牛仔短裤、黑色过膝皮质长靴')
    p = p.replace('暖','冷')
    if append_rule and '整体冷色调' not in p and '全片统一冷色调' not in p:
        p = p + ' ' + COLD_RULE
    return p


def main():
    script = parse_script()
    # Use the final 24-shot dialogue table wording where it is richer/more exact than the prose draft.
    overrides = {
        'G03': ['林默低语：别怕，我会找到他的。'],
        'G07': ['林默旁白：她总说，做过的事都会留下痕迹。'],
        'G08': ['妻子录音：林默……'],
        'G17': ['妻子录音：林默，我一直相信你。'],
        'G18': ['林默录音：我是你丈夫。〔停顿〕你敢举报我？'],
        'G19': ['妻子同期兼录音：你替他们伪造物证，我全录下了。明早交给警方。'],
        'G24': ['林默画外同期：没有。楼上很安静。'],
    }
    for sid, lines in overrides.items():
        script[sid]['dialogues'] = lines
    shots = parse_shots()
    for _s in shots:
        _s['first_prompt'] = cold_fix(_s['first_prompt'])
        _s['eight_blocks'] = cold_fix(_s['eight_blocks'])
    assets_dir = BASE / 'assets'
    refs_map = {}
    # Include every asset file planned by the handbook (needed subset is generated).
    asset_names = []
    for f in sorted(assets_dir.glob('*.png')):
        asset_names.append(f.name)
    for f in asset_names:
        refs_map[f] = str((assets_dir / f).relative_to(ROOT)).replace('\\', '/')

    scene_refs = {
        'scene_spray': 'v4素材/场景参考/01_喷瓶清理现场_190c.png',
        'scene_cat': 'v4素材/场景参考/02_门廊喂猫_a836.png',
        'scene_stairs': 'v4素材/场景参考/03_楼道背影_b4bd.png',
        'scene_trophy': 'v4素材/场景参考/04_奖杯茶几_c17b.png',
        'scene_leave': 'v4素材/场景参考/05_客厅离开_f31d.png',
        'scene_glovesA': 'v4素材/场景参考/06_手套与工具箱_4b5.png',
        'scene_closeeyes': 'v4素材/场景参考/07_合眼特写_8c5e.png',
        'scene_glovesB': 'v4素材/场景参考/08_手套与工具箱_20e1.png',
    }
    for k, v in scene_refs.items():
        if (ROOT / v).is_file(): refs_map[k] = v
    scene_extra = {
        'G01': ['scene_spray', 'scene_glovesB'], 'G02': ['scene_glovesA'], 'G03': ['scene_closeeyes'],
        'G05': ['scene_glovesA'], 'G07': ['scene_glovesB'], 'G08': ['scene_glovesA'], 'G09': ['scene_trophy'],
        'G10': ['scene_cat'], 'G11': ['scene_cat'], 'G12': ['scene_cat'], 'G16': ['scene_glovesB'],
        'G17': ['scene_glovesA'], 'G18': ['scene_glovesB'], 'G21': ['scene_trophy'], 'G22': ['scene_glovesA'],
        'G23': ['scene_cat'], 'G24': ['scene_cat', 'scene_stairs'],
    }
    segments, bridges, units, sfx, dialogue_events, text_cues = [], [], [], [], [], []
    cursor = 0
    cue_seq = 0
    style_cycle = [
        ('foreground_wipe', 'a dark coat sleeve crosses the lens and fills the frame before the next subjective space emerges', 'one slow lateral tracking move', 'cloth_rasp'),
        ('light_flicker', 'red-blue light fails into one beat of darkness and daylight softly exposes the next space', 'short push into black then pull out', 'electrical_sub_drop'),
        ('whip_pan', 'a rapid rightward whip pan streaks the room and lands without a cut on the next composition', 'single rightward whip pan', 'whip_whoosh'),
        ('ink_bloom', 'dark crimson nonfigurative ink rolls from frame edges into a brief full occlusion, revealing the next scene', 'slow push through the occlusion', 'wet_reverse'),
        ('black_fog', 'thick black haze crosses the lens and thins to reveal the next first-person composition', 'a restrained continuous forward drift', 'sub_rumble'),
        ('match_tunnel', 'the camera passes through the darkest reflection and emerges into the cold next detail', 'continuous push through black negative space', 'reverse_breath'),
        ('foreground_wipe', 'a white latex glove fills the entire image and drops away to reveal the next scene', 'single short left-to-right slide', 'latex_whoosh'),
        ('glitch', 'one restrained analog light tear sweeps across frame like a failing fluorescent exposure and clears to the next composition', 'single handheld drift', 'tape_glitch'),
        ('dark_doorway', 'a dark door jamb fully masks the lens and reveals the next space in the same direction', 'single lateral doorway slide', 'door_sub_hit'),
    ]
    for i, sh in enumerate(shots):
        sid = sh['id']
        orig = sh['duration']
        dur = FAST_DURATIONS[sid] if FAST else max(2, min(15, int(round(orig * SCALE))))
        sc = script[sid]
        parts = sections_of(sh['eight_blocks'])
        # Reference assets specified by the handbook for this shot.
        ref_block = parts.get('素材上传顺序与边界', '')
        refs = list(dict.fromkeys(re.findall(r'@图片\d+＝([^；\n。]+?\.png)', ref_block)))
        refs = list(dict.fromkeys(refs + [x for x in scene_extra.get(sid, []) if x in refs_map]))
        refs = [x for x in refs if '手机' not in x]
        if sid in WIFE_SHOT_IDS and 'REF_女主_用户.png' in refs_map:
            refs = list(dict.fromkeys(refs + ['REF_女主_用户.png']))
        # Handoff / ending description. 2/3 节奏重写：旧时长/时间码改为新时长与自然交接描述；全片无手机入画。
        g10_g12_total = sum(FAST_DURATIONS[x] for x in ('G10', 'G11', 'G12'))
        handoff = parts.get('交接状态', '').strip()
        first_prompt = NO_PHONE_FIRST_PROMPTS.get(sid, sh['first_prompt'].strip())
        first_prompt = apply_phone_fix(cold_fix(first_prompt, append_rule=False))
        if sid in PHONE_HANDOFF_OVERRIDE:
            handoff = PHONE_HANDOFF_OVERRIDE[sid]
        else:
            handoff = apply_phone_fix(cold_fix(handoff, append_rule=False)) if handoff else handoff
        handoff = handoff.replace('总计6秒', f'总计{g10_g12_total}秒').replace('02:00', '片尾') if handoff else handoff
        append = (' 严格 16:9 横屏，3840×2160，24fps，真实电影摄影质感；整体冷色调，低饱和冷蓝冷青阴影、冷白光源、压低黄橙；画面内不得出现任何字幕、花字、水印、标志、可读文字或品牌；'
                  '以列出的资产参考图及用户提供的场景参考图锁定同一人物身份、服装、道具造型、空间结构、冷色调光向与第一人称手部构图，不把多视图资产拼版当作首帧；参考图只作资产一致性与场景氛围参考。')
        if sid in WIFE_SHOT_IDS: append += ' ' + WIFE_RULE
        append += ' ' + NO_PHONE_RULE
        start_prompt = first_prompt + append
        end_prompt = first_prompt + ' 本镜结束状态：' + handoff + append
        # H3 prompt: 2/3 节奏重写版；保留手册连续性/摄影机/交接与禁止项，按新时长重写动作节拍与手机/女主约束。
        vis = []
        vis.append(f'16:9横屏，24fps，{dur}秒一条连续主观镜头；机位始终是林默的眼睛（除明确镜面反射），不得切到第三人称旁观。整体冷色调：冷蓝冷青阴影、冷白光源、低饱和，压低黄橙与高饱和色；场景参考用户提供的冷蓝红霓虹、深色公寓、白手套第一人称手部构图与真实悬疑电影质感。')
        mode = (f'多参考图生视频，一条连续主观镜头，2/3 快节奏重写版，本镜时长 {dur} 秒；16:9、24fps、目标3840×2160。'
                '禁止慢动作或重复动作补时；平台档位若长于本镜时，生成覆盖完整动作的短素材后精确裁切到本镜时长，保留本镜首尾状态；无内置切镜、字幕、片名或配乐。')
        vis.append(mode)
        for key in ('人物与空间连续性', '美术与真人质感', '摄影机与光学'):
            if parts.get(key):
                txt = apply_phone_fix(cold_fix(parts[key], append_rule=False))
                if sid == 'G01' and key == '人物与空间连续性':
                    txt = txt.replace('右手按本镜动作需要使用镊子、触控笔或奖杯，左手空着不拿手机；', '本镜为第一幕，主角双手空着，不拿任何手机；画面中不得出现手机。')
                    txt = txt.replace('左手空着不拿手机', '左手空着')
                vis.append('【' + key + '】' + txt)
        moving = parts.get('镜头推进与声音同步', '')
        moving = moving.split('声音按后期声音表完成：')[0].strip()
        rewritten_moving = rewrite_action_v4(sid, moving, orig, dur)
        vis.append('【镜头推进与动作】' + rewritten_moving)
        if handoff: vis.append('【交接状态】' + handoff)
        if parts.get('局部禁止项'):
            forbid = apply_phone_fix(cold_fix(parts['局部禁止项'], append_rule=False))
            vis.append('【局部禁止项】' + forbid)
        if sid in WIFE_SHOT_IDS:
            vis.append('【女主参考图绑定】' + WIFE_RULE)
        vis.append('【全片无手机约束】' + NO_PHONE_RULE)
        vis.append(COLD_RULE)
        vis.append('本镜视频模型只生成画面与非语言动作环境声；不要生成可听对白、旁白、歌词或人声台词；角色说话只做自然口型，全部对白与旁白由后期统一音轨添加。'
                   'No audible dialogue, no singing, no generated speech in this clip. '
                   'no on-screen text, no captions, no subtitles, no logos, no watermarks, no overlay graphics.')
        sound_line = cold_fix(sc.get('sound') or '', append_rule=False)
        sound_line = apply_phone_fix(sound_line)
        sound_line = sound_line.replace('；音乐轻入','').replace('；音乐彻底停止','').replace('；音乐逐渐收空','')
        sound_line = sound_line.replace('约01:25进入“你敢举报我”', f'在本镜约{G18_CHUNK_OFFSETS[1]}秒进入“你敢举报我”')
        vis_text = ' '.join(x for x in vis if x)
        vis_text = vis_text.replace('短素材生成后只取1秒，禁止慢动作补时。', '保留挥爪勾布动作段，禁止慢动作补时。')
        vis_text = vis_text.replace('G10至G12组成三个真实剪辑镜头，总计6秒。', f'G10至G12组成三个真实剪辑镜头，总计{g10_g12_total}秒。')
        vis_text = vis_text.replace('抓痕清楚停留约1秒', '抓痕清楚停留约1.3秒')
        vis_text = vis_text.replace('02:00', '片尾')
        vis_text = apply_phone_fix(vis_text)
        if '全片无手机规则' not in vis_text:
            vis_text += ' ' + NO_PHONE_RULE
        prompt = ('integrated_multimodal_description: ' + vis_text + '\n\n' +
                  'overall_soundscape: Diegetic non-verbal ambience and action-only sound bed, no intelligible speech: ' + sound_line +
                  ' Controlled room tone and natural breathing only; all spoken dialogue and voice-over are added in unified post-production.\n\n' +
                  'non_diegetic_music: N/A - absolutely no background music, no score, no violin, no instruments, no sung voices. The continuous solo-violin score is added only in post-production.')
        prompt = SPECIAL_CLEAN_PROMPTS.get(sid, prompt)
        shot_obj = dict(index=1, start=0.0, end=float(dur), framing='第一人称主观镜头（见八区块摄影机与光学）',
                        action=rewritten_moving[:1600], camera=dict(move=parts.get('摄影机与光学', '）。')[:220], lens='见分镜',
                                                            axis='保持林默眼位与空间左右关系', focus='见分镜'),
                        transition_out=dict(type='to_next_bridge', motivation='按手册镜头交接状态进入桥段'))
        segment = dict(id=sid, title=sh['title'], kind='shot', mode='single_take', duration=dur, shots=[shot_obj],
                       start_prompt=start_prompt, end_prompt=end_prompt, prompt=prompt, prompt_file=f'prompts/{sid}.txt',
                       refs=dict(start=refs, end=refs),
                       keyframes=dict(first=f'keyframes/{sid}_first.png', last=f'keyframes/{sid}_last.png'),
                       video=f'clips/{sid}/video.mp4',
                       audio_policy=dict(keep_diegetic=True, non_diegetic_music='N/A', dialogue='Post-produced unified voice track; H3 visuals only'))
        segments.append(segment)
        start_frame = cursor
        end_frame = cursor + dur * FPS
        shot_start = start_frame / FPS
        shot_dur = dur
        units.append(dict(id=sid, kind='shot', start=shot_start, end=end_frame/FPS, start_frame=start_frame, end_frame=end_frame,
                          source=f'clips/{sid}/video.mp4', duration=dur, aligned_beat=int(start_frame/12)))
        # dialogue events: exact script lines from script handheld; times scaled proportionally within shot.
        at_fracs = {'G01': .12, 'G02': .10, 'G03': .12, 'G04': .14, 'G06': .18, 'G07': .10, 'G08': .12,
                    'G12': .10, 'G13': .12, 'G14': .10, 'G16': .10, 'G17': .08, 'G18': .08, 'G19': .08,
                    'G20': .10, 'G22': .08, 'G23': .12, 'G24': .10}
        for j, dl in enumerate(sc['dialogues']):
            label, text = extract_dialogue_label(dl)
            # speaker/id policies
            if label.startswith('林默'):
                speaker, voice = 'S1', 'Microsoft Kangkang'
            elif label.startswith('妻子'):
                speaker, voice = 'S2', 'Microsoft Huihui'
            elif label.startswith('老奶奶'):
                speaker, voice = 'S4', 'Microsoft Yaoyao'
            else:
                speaker, voice = 'S3', 'Microsoft Kangkang'
            # G18 line has an internal pause; keep as one TTS line with pause handled by metadata
            frac = at_fracs.get(sid, .1) + j * 0.45
            local_at = {'G01': 0.3, 'G04': 0.25, 'G06': 0.1, 'G07': 0.2, 'G08': 5.0,
                        'G13': 0.6, 'G14': 0.4, 'G16': 0.3, 'G17': 4.2, 'G18': G18_CHUNK_OFFSETS[0],
                        'G19': 0.35, 'G20': 0.4, 'G22': 0.5, 'G23': 0.5, 'G24': 0.15}
            dstart = shot_start + local_at[sid] if sid in local_at else shot_start + frac * shot_dur
            ev = dict(id=f'{sid}-dl{j+1}', shot=sid, speaker=speaker, voice=voice,
                      label=label, text=text, start=round(dstart, 3),
                      shot_start=round(shot_start, 3), shot_end=round(shot_start+shot_dur, 3),
                      phone=(('录音' in label) and sid != 'G19') or sid in ('G08','G17','G18') or ('电话' in label))
            if sid == 'G18':
                ev['chunk_starts'] = [round(shot_start + off, 3) for off in G18_CHUNK_OFFSETS]
            dialogue_events.append(ev)
        # text cue for male monologue (S1 spoken lines) + G18 recording + title.
        if sid in ('G01','G02','G03','G04','G07','G12','G14','G16','G22','G24'):
            # use first S1 dialogue line(s) in this shot; collect matching dialogue events
            evs = [e for e in dialogue_events if e['shot'] == sid and e['speaker'] == 'S1']
            for e in evs:
                cue_seq += 1
                text = e['text']
                emph_map = {
                    'G01': '凶手', 'G02': '痕迹', 'G03': '找到', 'G04': '找出来', 'G07': '痕迹',
                    'G12': '没事', 'G14': '相信', 'G16': '忽略', 'G22': '分得清', 'G24': '安静'}
                emph = emph_map.get(sid, '')
                cue_dur = min(max(2.2, len(text) * 0.16), max(2.0, shot_dur * 0.72))
                cue_start = e['start']
                if cue_start + cue_dur > shot_start + shot_dur - 0.15:
                    cue_dur = max(1.2, shot_start + shot_dur - 0.15 - cue_start)
                art = [cue_seq % 2, 0.50, [0.24, 0.34, 0.52, 0.68, 0.80][cue_seq % 5], 0.085 if len(text) <= 12 else 0.075, 0.025, [4, 2, 1, 3][cue_seq % 4]]
                text_cues.append(dict(id=f'v4mono{cue_seq:02d}', text=text, emphasis=emph, start=round(cue_start, 3), duration=round(cue_dur, 3),
                                      end=round(cue_start+cue_dur, 3), start_frame=round(cue_start*FPS), end_frame=round((cue_start+cue_dur)*FPS),
                                      art=art, style='blood_smoke' if cue_seq % 3 else 'ink_bloom', seed=6100+cue_seq,
                                      position='center', scale=0.09, color='#a80b16', font='C:/Windows/Fonts/msyhbd.ttc', kind='monologue'))
        if sid == 'G18':
            # male recorded line emphasised, same golden/cyan contrasting look, kept inside G18
            for j, (txt, em) in enumerate([('我是你丈夫。','丈夫'), ('你敢举报我？','举报')]):
                cue_seq += 1
                t = shot_start + G18_CHUNK_OFFSETS[j]
                d = 2.0
                text_cues.append(dict(id=f'v4rec{cue_seq:02d}', text=txt, emphasis=em, start=round(t,3), duration=round(d,3), end=round(t+d,3),
                                      start_frame=round(t*FPS), end_frame=round((t+d)*FPS),
                                      art=[1, 0.50, 0.60 if j else 0.4, 0.095, 0.045, 1], style='glitch', seed=6200+cue_seq,
                                      position='center', scale=0.10, color='#a80b16', font='C:/Windows/Fonts/msyhbd.ttc', kind='recording'))
        # bridges between adjacent segments
        if i < len(shots) - 1:
            # determine next shot start / current cursor currently end of shot; bridge then next shot
            bid = f'b{i+1:02d}'
            nxt = shots[i+1]
            style, effect, move, sfx_name = style_cycle[i % len(style_cycle)]
            bprompt = (f'SINGLE CONTINUOUS SHOT first-person POV transition, 16:9 landscape, 24fps, {BRIDGE_GEN} seconds, no cuts, no jump cuts, no male face; overall cold cyan-blue color grade, cool white light, low saturation, suppress warm yellow/orange. '
                       f'Begin EXACTLY on the supplied actual last frame of {sid} and end EXACTLY on the supplied actual first frame of {nxt["id"]}. '
                       f'Main camera movement: {move}. One principal effect only: {effect}. Preserve the end-frame and start-frame first-person hand, prop, room and lighting continuity; '
                       f'no new narrative objects. No on-screen text, no captions, no subtitles, no logos, no watermarks. '
                       f'No audible dialogue, no speech, no singing. non_diegetic_music: N/A - no background music, no score, no violin, no instruments; only diegetic transition ambience.')
            # Bridge unit occupies BRIDGE_DUR*FPS = 48 frames after shot
            bframes = int(round(BRIDGE_DUR*FPS))
            bstart = cursor + dur*FPS
            bridges.append(dict(id=bid, kind='bridge', **{'from': sid, 'to': nxt['id']}, duration=BRIDGE_DUR,
                                generated_duration=BRIDGE_GEN, style=style,
                                first_frame=f'frames/boundaries/{sid}_last.png', last_frame=f'frames/boundaries/{nxt["id"]}_first.png',
                                video=f'bridges/{bid}/video.mp4', prompt_file=f'prompts/{bid}.txt',
                                trim_frames=dict(head=1, tail=1), trim=dict(head_frames=1, tail_frames=1),
                                sfx=f'audio/sfx/{bid}_{sfx_name}.wav', prompt=bprompt))
            units.append(dict(id=bid, kind='bridge', start=bstart/FPS, end=(bstart+bframes)/FPS, start_frame=bstart, end_frame=bstart+bframes,
                              source=f'bridges/{bid}/video.mp4', duration=BRIDGE_DUR, head_frames=1, tail_frames=1,
                              aligned_beat=int(bstart/12)))
            sfx.append(dict(id='sfx_'+bid, event='bridge', ref=bid, start=bstart/FPS, duration=BRIDGE_DUR, type=sfx_name,
                            level_db=-9, fade_in=.02, fade_out=.5, source=f'audio/sfx/{bid}_{sfx_name}.wav', license='original deterministic synthesis'))
            cursor = bstart + bframes
    # title cue last ~1.8s of final shot
    cursor = units[-1]['end_frame']
    last = segments[-1]
    last_start = next(u['start'] for u in units if u['id'] == last['id'])
    title_start = last_start + last['duration'] - 1.8
    text_cues.append(dict(id='v4title', text='白手套', emphasis='手套', start=round(title_start,3), duration=1.8,
                          end=round(title_start+1.8,3), start_frame=round(title_start*FPS), end_frame=round((title_start+1.8)*FPS),
                          art=[0, 0.50, 0.50, 0.225, 0.055, 4], style='blood_smoke', seed=6301,
                          position='center', scale=0.22, color='#a80b16', font='C:/Windows/Fonts/msyhbd.ttc', kind='title'))
    # text hit sfx for each cue
    for c in text_cues:
        sfx.append(dict(id='sfx_'+c['id'], event='text_hit', ref=c['id'], start=c['start'], duration=min(2.0, c['duration']),
                        type='heartbeat' if c.get('kind') in ('monologue','title') else 'deep_boom_reverse_cymbal',
                        level_db=-11 if c.get('kind') != 'title' else -5, source=f'audio/sfx/{c["id"]}_hit.wav',
                        license='original deterministic synthesis'))
    # Music sections derived from actual timeline groups
    def span(ids):
        ss = [u for u in units if u['id'] in ids]
        return round(min(u['start'] for u in ss), 3), round(max(u['end'] for u in ss), 3)
    groups = [('cold_open', ['G01','G02','G03','G04','G05'], .20), ('daylight_memory', ['G06'], .46),
              ('investigation', ['G07','G08','G09'], .50), ('porch_cat', ['G10','G11','G12'], .34),
              ('warm_truth', ['G13'], .52), ('unease', ['G14','G15','G16'], .62),
              ('recording', ['G17','G18'], .72), ('confrontation', ['G19','G20','G21'], .95),
              ('aftermath', ['G22'], .40), ('police', ['G23','G24'], .90)]
    sections = []
    for name, ids, intensity in groups:
        a, b = span(ids); sections.append(dict(name=name, start=a, end=b, intensity=intensity))
    # ensure continuous coverage through bridges between groups? sections can overlap gaps silently; fill gaps by neighbor sections? music synth uses sections; make continuous by filling from each group's start to next group start maybe simpler:
    secs2 = []
    for idx, sec in enumerate(sections):
        start = sec['start']
        end = sections[idx+1]['start'] if idx+1 < len(sections) else cursor/FPS
        secs2.append(dict(name=sec['name'], start=start, end=end, intensity=sec['intensity']))
    sections = secs2
    total_seconds = cursor / FPS
    project = dict(
        schema_version=2, version=2, id='white-gloves-v4', title='白手套 · 第四版（2/3快节奏·第一人称·16:9冷色调）',
        fps=FPS, target_duration=total_seconds, target_duration_seconds=total_seconds,
        source_script='v4素材/最终版-白手套_剧本与24镜分镜表(1).docx',
        source_prompts='v4素材/最终版-白手套AI资产与24镜提示词.docx',
        refs=refs_map,
        format=dict(width=3840, height=2160, fps=24, target_duration_seconds=total_seconds, loudness_lufs=-14, true_peak_dbtp=-1),
        image=dict(model='gpt-image-2.6-free', size='4096x2304'),
        video=dict(aspect_ratio='16:9', megapixels=0.98, high_duration_megapixels=0.8, source_native_resolution='landscape 16:9; delivery 3840x2160'),
        characters=dict(
            S1=dict(name='林默', speaker_id='S1', voice='Microsoft Kangkang', voice_mode='unified_post_tts_single_voice', voice_desc='统一中国成年男声，低沉克制；全部独白与录音中的林默均由同一配音底稿生成'),
            S2=dict(name='妻子', speaker_id='S2', voice='Microsoft Huihui', voice_mode='unified_post_tts_single_voice', voice_desc='统一成年女声；录音与同期由同一配音底稿生成'),
            S3=dict(name='便衣警察', speaker_id='S3', voice='Microsoft Kangkang', voice_mode='unified_post_tts_single_voice', voice_desc='成年男声，门廊问话，后期统一配音'),
            S4=dict(name='邻居老奶奶', speaker_id='S4', voice='Microsoft Yaoyao', voice_mode='unified_post_tts_single_voice', voice_desc='年长女声，白天楼道'),
        ),
        music=dict(mode='single_continuous_track', duration_seconds=total_seconds, bpm=120, master='audio/bgm.wav', beat_map='audio/beat_map.json',
                   source='original deterministic procedural solo-violin composition with rests, tremolo swells and dramatic dynamics', seed=20261219,
                   instrument='solo violin (bowed string synthesis) as intermittent background, following plot ups and downs', sections=sections),
        segments=segments, bridges=bridges, text_cues=text_cues, sfx_cues=sfx,
        dialogue_policy=dict(target='unified post-production voice track; one voice per role; H3 clips carry visuals and non-speech ambience only',
                             voices={k: v for k,v in [('S1','Microsoft Kangkang'),('S2','Microsoft Huihui'),('S3','Microsoft Kangkang'),('S4','Microsoft Yaoyao')]},
                             note='S1 monologue + S1 recorded line share Microsoft Kangkang; S2 all wife lines share Huihui; S4 Yaoyao; S3 Kangkang processed lower for police distinction.'),
        timeline=dict(fps=FPS, units=units, beat_map='audio/beat_map.json', total_frames=cursor),
        render=dict(width=3840, height=2160, fps=24, overlay='text/overlay/overlay_ink_v3_hero.mov',
                    final_output='output/white-gloves-v4.mp4', overlay_engine='Ink V3 Hero shader renderer (film_v2_ink.py) at 3840x2160 landscape', seed=20261219,
                    color_grade='colorbalance=rs=-0.06:gs=-0.015:bs=0.12:rm=-0.045:gm=-0.01:bm=0.08:rh=-0.035:gh=-0.01:bh=0.06,eq=brightness=-0.035:contrast=1.12:saturation=0.78:gamma=0.97,vignette=PI/5'),
        provenance=dict(source='v4素材 docx only; no V1/V2/V3 media reused', v1_media_reuse=False, v2_media_reuse=False, v3_media_reuse=False,
                        pace_factor_vs_previous='2/3', previous_timeline_seconds=254, fast_durations=FAST_DURATIONS,
                        scale_factor=SCALE, original_duration=120, timeline_seconds=total_seconds,
                        style_reference_dir='v4素材/风格参考 (8 张用户冷暗写实犯罪电影风格参考，用于全片冷色/低照度/硬对比/暗部层次/真实胶片质感与最终 color_grade)',
        notes='2026-12-17 user asked not to crush to 1/2 but compress to 2/3 and rewrite prompts for video regeneration: 24 shots 208s -> 139s (2/3), bridges 46s, total 185s; prompts rewritten per-shot for 2/3 pacing, phone screens always off/dark, heroine bound to user reference with black shorts outfit; H3 visuals only; post TTS unified narrator; solo violin continuous score; Ink V3 Hero kinetic horror typography for monologue.')
    )
    for d in ['prompts','keyframes','clips','bridges','frames/boundaries','audio/voice','audio/stems','audio/sfx','text/overlay','output','manifests','assets']:
        (BASE/d).mkdir(parents=True, exist_ok=True)
    for s in segments: (BASE/s['prompt_file']).write_text(s['prompt'], encoding='utf-8')
    for b in bridges: (BASE/b['prompt_file']).write_text(b['prompt'], encoding='utf-8')
    for name, obj in [('project.json', project), ('timeline.json', project['timeline']), ('text/text_cues.json', text_cues),
                      ('sfx_cues.json', sfx), ('dialogue_events.json', dialogue_events)]:
        (BASE/name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Authored V4: {len(segments)} shots, {len(bridges)} bridges, {len(text_cues)} text cues, {len(sfx)} sfx, {len(dialogue_events)} dialogue events, {cursor} frames / {cursor/FPS:.2f}s')


if __name__ == '__main__':
    main()
