#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《白手套》V5 规划脚本（HappyWan official · 720P 16:9 · 冷色调）。

从 V4 已确认的 24 镜剧本/节奏/视觉要求派生 V5 独立项目：
- 源剧本改为 `v5素材/最终版-白手套_剧本与24镜分镜表(2).docx`（与 (1) 内容一致，仅记录 V5 源）。
- 不复用 V4 的 H3 三字段提示词；逐镜重写为 HappyWan 友好的自然语言提示词。
- 不重做 48 关键帧：以 V4 已确认首帧关键帧作为 HappyWan `image` 首帧条件图（API 实测支持 data URL）。
- 24 镜时长完全沿用 V4 185s 时间线；API 最短 4s，短镜（G10/G11/G12）按 4s 生成后裁切。
- 23 桥段 2s：用 V5 真实尾帧/首帧边界帧，API 4s 生成后按前 2s 裁切（单图首帧条件，尾帧仅作提示与质检比对）。
- 全片无手机/手持设备/屏幕界面；女主绑定 v4素材/女主参考_用户.png；无字幕/水印/人声/配乐。
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V4 = ROOT / "data/film-projects/white-gloves-v4"
V5 = ROOT / "data/film-projects/white-gloves-v5"
V5_SOURCE_SCRIPT = "v5素材/最终版-白手套_剧本与24镜分镜表(2).docx"
V4_SOURCE_PROMPTS = "v4素材/最终版-白手套AI资产与24镜提示词.docx"
V4_WIFE_REF = "v4素材/女主参考_用户.png"
FPS = 24
TARGET_DURATION = 185.0
BRIDGE_DURATION = 2.0
BRIDGE_GENERATED_DURATION = 4
TARGET_W, TARGET_H = 1280, 720
API_MIN_DURATION = 4

COLD_STYLE = (
    "冷暗写实犯罪悬疑电影实拍质感：低饱和冷蓝、冷青、冷灰阴影，冷白光源，压低暖黄与橙色，高反差暗部层次，"
    "真实肤理、布料纹理与轻微胶片颗粒，16:9 横屏宽银幕构图，1280x720，24fps。"
)
NO_PHONE_RULE = (
    "全片无手机规则：本片任何镜头、任何人物都不得出现手机、黑屏手机、手持设备、手机屏幕亮光、界面、波形或回放页，"
    "也不得出现用手机拍摄的第一人称画面；手机完全不入画，录音与回放只通过人物反应与后期音轨表现。"
)
NO_TEXT_RULE = (
    "画面内不得出现任何字幕、片名、花字、水印、标志、可读文字、品牌或叠加图形；奖杯铭牌保持留白，片名与动效文字统一后期制作。"
)
NO_VOICE_MUSIC_RULE = (
    "本镜只生成画面与无语言的现场环境/动作声；不要生成可听人声对白、旁白、歌词、口型配音或任何背景音乐/配乐/小提琴，"
    "全部对白、旁白、小提琴配乐与后期音效由后期统一音轨添加。"
)
WIFE_RULE = (
    "女主（妻子）严格以用户女主参考图（v4素材/女主参考_用户.png）为唯一人物与造型锚点：脸型五官、微卷挑染中分长发不变，"
    "固定穿黑色无袖短款上衣、黑色牛仔短裤、黑色过膝皮质长靴，左无名指素面婚戒；不得换成其他人物或服装。"
)

REF_DESCRIPTIONS = [
    ("C01", "林默：30 岁中国男性，深灰风衣、白衬衫、细框眼镜"),
    ("C02", "妻子：按女主参考图的 30 岁中国女性，黑色无袖短款上衣、黑色牛仔短裤、黑色过膝皮质长靴、左无名指素面婚戒"),
    ("C03", "邻居老奶奶：约 70 岁中国女性，朴素家常衣装"),
    ("C04", "便衣刑警：中年中国男性，深色外套，克制神情"),
    ("C05", "成年狸花猫：自然体型与毛色"),
    ("P01", "白色乳胶手套（手指贴合、真实褶皱）"),
    ("P02", "银色工具箱：镊子、黑色触控笔、空透明物证袋"),
    ("P04", "金色记者奖杯：金属质感，铭牌留白无字"),
    ("P05", "夫妻素面婚戒，戴左无名指"),
    ("P06", "无品牌猫条包装，无可读文字"),
    ("P07", "老人菜篮与蔬菜，无品牌文字"),
    ("P08", "林默左腕内侧三道浅红抓痕与风衣袖口散线"),
    ("S01", "公寓客厅空间结构、冷白灯与窗外冷青/红蓝霓虹光向"),
    ("S02", "公寓卫生间镜面空间与冷白灯光"),
    ("S03", "旧社区楼梯转角，白天低饱和冷调自然光"),
    ("S04", "楼下门廊夜间空间、冷白壁灯与冷青环境光"),
    ("scene_", "用户场景参考图，只锁空间结构、光向与冷色氛围"),
    ("REF_女主", "用户女主参考图，锁定脸型五官、发型与黑色短裤长靴造型"),
]

BRIDGE_STYLE_CN = {
    "foreground_wipe": "深色风衣袖子或白色乳胶手套从镜头前横扫遮满画面，再滑开露出下一主观空间",
    "light_flicker": "红蓝光闪烁一瞬暗下，冷白光渐亮露出下一空间",
    "whip_pan": "向右快速摇镜形成运动拖影，无切镜落到下一构图",
    "ink_bloom": "暗红墨色从画面边缘漫入短暂遮满画面，再退开露出下一场景",
    "black_fog": "浓黑雾气掠过镜头并散开，露出下一第一人称构图",
    "match_tunnel": "镜头穿过最暗的反射黑色区域，进入下一冷色细节",
    "glitch": "一道克制的模拟信号撕裂/荧光闪烁扫过画面，恢复为下一构图",
    "dark_doorway": "暗色门框完全遮住镜头，再沿同方向滑出下一空间",
}
BRIDGE_MOVE_CN = {
    "foreground_wipe": "一个缓慢横移后回归稳定的第一人称运镜",
    "light_flicker": "短促前推至暗部再缓慢拉出",
    "whip_pan": "一次向右快速摇镜",
    "ink_bloom": "穿过墨色遮挡的缓慢前推",
    "black_fog": "克制连续向前漂移",
    "match_tunnel": "穿过黑色负空间的连续前推",
    "glitch": "一次轻微手持漂移",
    "dark_doorway": "沿门框方向单次横移",
}

ACTION_PREAMBLE_RE = re.compile(r"^【2/3 快节奏重写｜本镜\s*[\d.]+\s*秒】.*?稳定到交接状态。\s*", re.S)
ACTION_REPLACEMENTS = [
    ("后期音轨开始播放同一段录音，画面无手机无屏幕", "双手保持静止，以轻微停顿暗示听见录音，画面无手机无屏幕"),
    ("后期音轨继续同一录音", "以手指停顿暗示继续听录音"),
    ("后期音轨播放林默“我是你丈夫”，句后留停顿，手指微微收紧，画面不出现手机或屏幕",
     "听见录音后手指微微收紧，句间停顿，画面不出现手机或屏幕"),
    ("后期音轨播放同一男声“你敢举报我”，脸不入画，身份通过同一后期声线确认，画面无手机无屏幕",
     "继续静默听录音，拇指停住，脸不入画，画面无手机无屏幕"),
    ("后期音轨呈现", "以手部与眼神反应暗示录音内容"),
    ("后期音轨内容", "录音内容"),
    ("后期录音底噪渐入作为声音暗示", "画面保持安静停顿"),
    ("后期录音开始播放", "以动作暗示录音开始"),
    ("后期音轨开始播放", "以动作暗示录音播放"),
]


def normalize_text(s: str) -> str:
    s = s or ""
    s = s.replace("，", "，").replace(" ", " ")
    return s.strip()


TITLE_OVERRIDES = {"G07": "沙发前沿的试探"}

CAMERA_REPLACEMENTS = [
    ("主观近看左手手机", "主观近看空着的左手"),
    ("主观俯看左手手机与下方工具箱", "主观俯看空着的左手与下方工具箱"),
    ("较G17切更紧的屏幕构图", "较G17切更紧的紧构图"),
    ("G22", "下一处"),
    ("G17", "上一镜"),
    ("G18", "下一镜"),
    ("G19", "下一镜"),
]


def clean_action(text: str) -> str:
    t = normalize_text(text)
    t = ACTION_PREAMBLE_RE.sub("", t)
    for a, b in ACTION_REPLACEMENTS:
        t = t.replace(a, b)
    # 清理残留的“后期音轨...”及可读引号台词，避免模型生成字幕或人声
    t = re.sub(r"后期音轨[^，。；]*", "人物以手部与眼神反应暗示录音内容", t)
    t = re.sub(r"后期录音[^，。；]*", "人物以手部反应暗示录音内容", t)
    t = re.sub(r"后期音轨播放[^。；]*", "以手部与眼神反应暗示录音内容", t)
    t = re.sub(r"“[^”]{1,40}”", "", t)
    t = re.sub(r"[，；]?接G\d+", "", t)
    t = re.sub(r"[；，]?遮挡切回G\d+[^；。]*", "，视线被前臂短暂遮挡后回到现在", t)
    t = t.replace("双手保持静止，双手保持静止", "双手保持静止")
    t = t.replace("；；", "；").strip("； 。，")
    return t


def clean_end_state(text: str) -> str:
    t = clean_action(text)
    t = t.replace("后期音轨呈现", "以手部停顿暗示")
    t = re.sub(r"“?你敢举报我”?结束", "听录音后保持静默", t)
    t = t.replace("；死亡结果已由开场呈现", "").replace("死亡结果已由开场呈现", "")
    t = t.strip("； 。，")
    return t


def clean_camera(text: str) -> str:
    t = normalize_text(text)
    for a, b in CAMERA_REPLACEMENTS:
        t = t.replace(a, b)
    return t.strip("； 。，")


def extract_first_desc(seg: dict) -> str:
    raw = (seg.get("start_prompt") or "").strip()
    raw = re.sub(r"^16:9[，,]\s*", "", raw)
    for marker in (" 真人悬疑电影实拍质感", " 严格 16:9 横屏", " 全片统一冷色调"):
        if marker in raw:
            raw = raw.split(marker, 1)[0].strip()
            break
    return raw.strip("； 。，")


def extract_end_state(seg: dict) -> str:
    raw = (seg.get("end_prompt") or "").strip()
    if "本镜结束状态：" in raw:
        raw = raw.split("本镜结束状态：", 1)[1].strip()
        for marker in (" 严格 16:9 横屏", " 真人悬疑电影实拍质感", " 全片统一冷色调"):
            if marker in raw:
                raw = raw.split(marker, 1)[0].strip()
                break
        return clean_end_state(raw)
    return ""


def describe_refs(ref_names: list[str]) -> str:
    out = []
    for key, desc in REF_DESCRIPTIONS:
        if any(str(n).startswith(key) for n in ref_names):
            if desc not in out:
                out.append(desc)
    return "；".join(out)


def build_happywan_shot_prompt(seg: dict, gen_dur: int) -> str:
    """把 V4 镜头视觉要求改写成 HappyWan 友好的自然语言提示词（非 H3 三字段格式）。"""
    sid = seg["id"]
    dur = float(seg["duration"])
    title = TITLE_OVERRIDES.get(sid, seg.get("title", ""))
    shots = seg.get("shots") or [{}]
    sh0 = shots[0] if shots else {}
    first_desc = extract_first_desc(seg)
    action = clean_action(sh0.get("action", ""))
    camera = clean_camera((sh0.get("camera") or {}).get("move", ""))
    ref_names = list((seg.get("refs") or {}).get("start", []))
    ref_desc = describe_refs(ref_names)
    wife = ("REF_女主_用户.png" in ref_names) or any(n.startswith("C02") for n in ref_names)
    end_state = extract_end_state(seg)

    parts = [
        f"冷暗写实犯罪悬疑电影实拍，16:9 横屏，720P，24fps，单条连续第一人称主观镜头，约 {gen_dur} 秒，无切镜。",
        "镜头始终是林默的眼睛（仅真实镜面可露出林默本人面部），不得切到第三人称旁观或他人主观。",
        f"本镜：{title}。",
        f"开场画面：{first_desc}。" if first_desc else "",
        f"动作与节奏：{action}。" if action else "",
        f"运镜：{camera}。" if camera else "",
        f"人物与道具一致性：{ref_desc}。" if ref_desc else "",
        WIFE_RULE if wife else "",
        f"镜头结束时保持交接状态：{end_state}。" if end_state else "",
        "节奏要求：动作因果清楚、不拖沓，禁止慢动作或重复动作补时。"
        + (f"本镜 API 最短档位为 {gen_dur} 秒，成片将裁切为前 {dur:g} 秒：请在开头约 {dur - 0.2:g} 秒内完成以下动作，随后保持稳定姿态与相同画面状态，不新增动作。"
           if dur < gen_dur else f"动作在约 {max(0.5, dur - 0.3):g} 秒内完成并稳定到最后。"),
        NO_PHONE_RULE,
        NO_TEXT_RULE,
        NO_VOICE_MUSIC_RULE,
        COLD_STYLE,
    ]
    return "\n".join(p for p in parts if p).strip() + "\n"


def build_happywan_bridge_prompt(bridge: dict, prev_seg: dict, next_seg: dict) -> str:
    style = bridge.get("style", "foreground_wipe")
    effect = BRIDGE_STYLE_CN.get(style, BRIDGE_STYLE_CN["foreground_wipe"])
    move = BRIDGE_MOVE_CN.get(style, "克制连续的第一人称过渡运镜")
    prev_end = extract_end_state(prev_seg) or clean_action((prev_seg.get("shots") or [{}])[0].get("action", ""))[-80:]
    next_first = extract_first_desc(next_seg)
    parts = [
        "冷暗写实犯罪悬疑电影实拍，16:9 横屏，720P，24fps，4 秒一条连续第一人称主观过渡镜头，无切镜、无跳切。",
        f"起始画面严格从提供的图片开始（上一镜 {prev_seg['id']} 的真实尾帧：{prev_end}）。",
        f"主运镜：{move}；唯一主要转场效果：{effect}。",
        f"过渡在前 2 秒内完成，随后画面稳定并靠近下一镜 {next_seg['id']} 的开场状态（{next_first}）；"
        "保持第一人称手部、道具、空间与冷色光向连续，不新增叙事物件，不出现人物正面脸部。",
        "后期按前 2 秒裁切为 2 秒桥段。",
        NO_PHONE_RULE,
        NO_TEXT_RULE,
        NO_VOICE_MUSIC_RULE,
        COLD_STYLE,
    ]
    return "\n".join(parts).strip() + "\n"


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def main():
    src_script = ROOT / V5_SOURCE_SCRIPT
    if not src_script.is_file():
        raise FileNotFoundError(f"V5 源剧本不存在：{src_script}")
    v4 = json.loads((V4 / "project.json").read_text(encoding="utf-8"))
    V5.mkdir(parents=True, exist_ok=True)
    for sub in ("prompts", "clips", "bridges", "frames/boundaries", "audio", "text", "output", "logs", "tmp"):
        (V5 / sub).mkdir(parents=True, exist_ok=True)

    segs = []
    for s in v4["segments"]:
        sid = s["id"]
        dur = float(s["duration"])
        gen_dur = max(API_MIN_DURATION, int(round(dur)))
        prompt = build_happywan_shot_prompt(s, gen_dur)
        (V5 / "prompts" / f"{sid}.txt").write_text(prompt, encoding="utf-8")
        v4_first = V4 / "keyframes" / f"{sid}_first.png"
        v4_last = V4 / "keyframes" / f"{sid}_last.png"
        if not v4_first.is_file():
            raise FileNotFoundError(f"缺少 V4 关键帧：{v4_first}")
        seg = {
            "id": sid,
            "title": s.get("title", ""),
            "kind": "shot",
            "mode": "single_take",
            "duration": dur,
            "generated_duration": gen_dur,
            "api_duration": gen_dur,
            "trim_policy": "crop_first_target_frames_at_24fps",
            "crop_frames": int(round(dur * FPS)),
            "shots": s.get("shots", []),
            "start_prompt": s.get("start_prompt", ""),
            "end_prompt": s.get("end_prompt", ""),
            "prompt": prompt,
            "prompt_file": f"prompts/{sid}.txt",
            "prompt_format": "happywan_natural_language_v5",
            "refs": s.get("refs", {"start": [], "end": []}),
            "source_keyframes": {
                "first": str(v4_first.relative_to(ROOT)).replace("\\", "/"),
                "last": str(v4_last.relative_to(ROOT)).replace("\\", "/"),
            },
            "input_image": str(v4_first.relative_to(ROOT)).replace("\\", "/"),
            "input_image_role": "V4 已确认首帧关键帧，作为 HappyWan image 首帧条件图（不重做关键帧）",
            "video": f"clips/{sid}/video.mp4",
            "raw_video": f"clips/{sid}/raw_happywan.mp4",
            "audio_policy": {
                "keep_diegetic": False,
                "non_diegetic_music": "N/A",
                "dialogue": "HappyWan 片段音频不入成片；统一后期配音、环境声、SFX 与小提琴配乐",
                "note": "HappyWan 输出音轨在本地处理时一律丢弃，避免不可控人声/音乐；环境与动作声由后期 stem 提供。",
            },
            "phone_policy": "画面禁止出现任何手机/手持设备/屏幕界面；已写入提示词",
        }
        segs.append(seg)

    bridges = []
    for i, b in enumerate(v4["bridges"]):
        prev_seg, next_seg = segs[i], segs[i + 1]
        bid = b["id"]
        prompt = build_happywan_bridge_prompt(b, prev_seg, next_seg)
        (V5 / "prompts" / f"{bid}.txt").write_text(prompt, encoding="utf-8")
        nb = dict(b)
        nb.update({
            "duration": BRIDGE_DURATION,
            "generated_duration": BRIDGE_GENERATED_DURATION,
            "api_duration": BRIDGE_GENERATED_DURATION,
            "crop_policy": "生成4秒，本地裁切为前50帧(约2.083s)，再按 trim head=1/tail=1 取中间48帧=2.0s",
            "prompt": prompt,
            "prompt_file": f"prompts/{bid}.txt",
            "prompt_format": "happywan_natural_language_v5",
            "video": f"bridges/{bid}/video.mp4",
            "raw_video": f"bridges/{bid}/raw_happywan.mp4",
            "trim_frames": {"head": 1, "tail": 1},
            "trim": {"head_frames": 1, "tail_frames": 1},
            "input_image": f"frames/boundaries/{prev_seg['id']}_last.png",
            "input_image_role": "V5 上一镜真实尾帧，作为 HappyWan image 首帧条件图",
            "target_last_frame": f"frames/boundaries/{next_seg['id']}_first.png",
            "target_last_frame_role": "V5 下一镜真实首帧，仅作提示词目标与 QC 端点比对；HappyWan 已验证字段只有单图 image，尾帧条件未验证",
            "api_image_input": "single_image_first_frame_only_verified",
            "sfx": b.get("sfx", f"audio/sfx/{bid}_bridge.wav"),
        })
        bridges.append(nb)

    project = {
        "schema_version": 2,
        "version": 2,
        "id": "white-gloves-v5",
        "title": "白手套 · 第五版（HappyWan official · 720P 16:9 · 冷色调）",
        "fps": FPS,
        "target_duration": TARGET_DURATION,
        "target_duration_seconds": TARGET_DURATION,
        "source_script": V5_SOURCE_SCRIPT,
        "source_script_sha256": sha_file(src_script),
        "source_prompts": V4_SOURCE_PROMPTS,
        "source_keyframes_from": "data/film-projects/white-gloves-v4/keyframes (V4 已完成 48 张，不重做)",
        "refs": v4.get("refs", {}),
        "format": {
            "width": TARGET_W, "height": TARGET_H, "fps": FPS,
            "target_duration_seconds": TARGET_DURATION,
            "loudness_lufs": -14, "true_peak_dbtp": -1,
        },
        "image": v4.get("image", {}),
        "video": {
            "provider": "hualong",
            "base_url_config": "config/hualong/config.json",
            "model": "HappyWan official",
            "aspect_ratio": "16:9",
            "resolution": "720p",
            "target_width": TARGET_W,
            "target_height": TARGET_H,
            "target_fps": FPS,
            "api_min_duration_seconds": API_MIN_DURATION,
            "api_max_duration_seconds": 45,
            "source_native_fps": 60,
            "image_input_field": "image",
            "image_input_format": "data URL (image/jpeg, crop/resize 1280x720) — 2026-12-17 实测可提交并生成",
            "audio_policy": "丢弃 HappyWan 原生音轨，统一后期声音",
            "source_native_resolution": "1280x720 (720P 16:9)",
        },
        "characters": v4.get("characters", {}),
        "music": v4.get("music", {}),
        "segments": segs,
        "bridges": bridges,
        "text_cues": v4.get("text_cues", []),
        "sfx_cues": v4.get("sfx_cues", []),
        "dialogue_policy": v4.get("dialogue_policy", {}),
        "timeline": v4.get("timeline", {}),
        "render": {
            "width": TARGET_W, "height": TARGET_H, "fps": FPS, "duration": TARGET_DURATION,
            "overlay": "text/overlay/overlay_ink_v3_hero.mov",
            "final_output": "output/white-gloves-v5.mp4",
            "overlay_engine": "Ink V3 Hero shader renderer (film_v2_ink.py) at 1280x720 landscape",
            "seed": v4.get("render", {}).get("seed", 20261219),
            "color_grade": v4.get("render", {}).get("color_grade", ""),
        },
        "provenance": {
            "source": "V5 由 V4 已确认 24 镜剧本/节奏/视觉要求派生；源剧本记录为 v5素材/最终版-白手套_剧本与24镜分镜表(2).docx",
            "v4_media_reuse": "仅复用 V4 关键帧作为 HappyWan 首帧条件输入与视觉参考；不复用 V4 视频/音频/透明层",
            "v1_media_reuse": False, "v2_media_reuse": False, "v3_media_reuse": False,
            "v4_video_audio_reuse": False,
            "pace_factor_vs_previous": "2/3",
            "fast_durations": {s["id"]: s["duration"] for s in segs},
            "timeline_seconds": TARGET_DURATION,
            "notes": "HappyWan official 4-45s 整数时长；目标 720P 16:9 1280x720/24fps 成片。24 镜沿用 V4 185s 时间线，"
                     "G10/G11/G12 以 4s 档生成后裁切；23 桥段以 4s 档生成后裁切为 2s。提示词为 HappyWan 自然语言新写，"
                     "非 H3 三字段格式；全片无手机/屏幕/手持设备，女主绑定用户参考图，冷色调，无字幕水印人声配乐。",
        },
    }

    (V5 / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # 时间线与对白事件来自 V4（同一 185s 时间线），作为 V5 独立副本；后续 assemble 会重写 timeline.json
    shutil.copy2(V4 / "timeline.json", V5 / "timeline.json")
    shutil.copy2(V4 / "dialogue_events.json", V5 / "dialogue_events.json")
    # 文本 cue 与 sfx cue 保持与 V4 一致（文字/片名同 V4）
    (V5 / "text").mkdir(exist_ok=True)
    (V5 / "text" / "text_cues.json").write_text(
        json.dumps(project["text_cues"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 校验：时长、镜数、桥数、无手机规则、女主、无 H3 三字段
    errors = []
    if len(segs) != 24 or len(bridges) != 23:
        errors.append(f"shots={len(segs)} bridges={len(bridges)}，应为 24/23")
    planned = sum(round(float(s["duration"]) * FPS) for s in segs) + sum(round(float(b["duration"]) * FPS) for b in bridges)
    if planned != round(TARGET_DURATION * FPS):
        errors.append(f"planned frames {planned} != {round(TARGET_DURATION * FPS)}")
    for s in segs:
        p = s["prompt"]
        if "手机" not in p or "不得出现手机" not in p:
            errors.append(f"{s['id']} 缺少无手机规则")
        for bad in ("integrated_multimodal_description:", "overall_soundscape:", "non_diegetic_music:"):
            if bad in p:
                errors.append(f"{s['id']} 残留 H3 字段 {bad}")
        if "REF_女主_用户.png" in (s.get("refs", {}).get("start") or []) and "黑色无袖短款上衣" not in p:
            errors.append(f"{s['id']} 女主镜头缺少服装绑定")
    if errors:
        raise SystemExit("V5 规划校验失败：\n- " + "\n- ".join(errors))

    report = {
        "project_id": "white-gloves-v5",
        "source_script": V5_SOURCE_SCRIPT,
        "source_script_sha256": project["source_script_sha256"],
        "shots": len(segs), "bridges": len(bridges),
        "planned_frames": planned, "planned_seconds": planned / FPS,
        "resolution": f"{TARGET_W}x{TARGET_H}", "fps": FPS,
        "api": project["video"],
        "short_shot_crop": {s["id"]: {"target_duration": s["duration"], "api_duration": s["api_duration"]}
                            for s in segs if s["duration"] < API_MIN_DURATION},
        "happywan_prompt_format": "natural_language_v5",
    }
    (V5 / "output" / "v5_plan_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
