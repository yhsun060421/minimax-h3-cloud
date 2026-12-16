# 恐怖片宣传片生成架构 v2 · AI Agent 执行指南

> 文档版本：v2.0（2026-12-17）
> 适用仓库：`yhsun060421/minimax-h3-cloud`（本地目录 `minimax-h3`）
> 首个落地项目：`data/film-projects/white-gloves/`（《白手套》AI 恐怖片宣传片）
> 文档性质：**给执行 Agent 的任务书 + 架构规范 + 验收标准**

---

## 0. 给执行 Agent 的总指令（先读这一节）

你的任务不是“改几个参数重新跑一遍”，而是：

1. **先审计并修补现有生视频架构**，在代码、数据 schema、文档层面解决下面列出的全部问题；
2. **再用新架构完整重跑《白手套》恐怖片宣传片**，输出新版 4K 成片与完整质检报告；
3. 所有改动必须可复现、可续跑、可追溯；保留旧版成果，不直接覆盖原始片段和旧成片。

### 0.1 五条不可违反的硬规则

1. **段间必须有过渡视频**：每两个相邻的 H3 叙事片段之间，用**前一个片段的真实尾帧**和**后一个片段的真实首帧**，通过 MiniMax H3 FL2VA 生成一条 2–5 秒的过渡桥段（bridge），并带高级感运镜/转场。不得再用 `ffmpeg concat` 直接硬切两个片段。
2. **段内必须有镜头、运镜与转场设计**：每个 15 秒以内的片段如果内部有多个镜头切换，必须在 `project.json` 的镜头表中拆出每个镜头和转场，并写入 MiniMax H3 提示词；不得只写一句笼统的“cinematic camera”。
3. **全片只允许一条连续 BGM**：禁止让 H3 每 15 秒各生成一段配乐再拼接。H3 片段提示词必须关闭非叙事配乐（`non_diegetic_music: N/A`），只保留对白、动作声和环境声；另生成一条 120–130 秒连续 BGM，做节拍分析，让镜头、转场、文字、音效卡在音乐节拍与叙事结构上。
4. **所有文字由后期代码叠加，不从 H3 出字**：H3 提示词必须写清 `no on-screen text, no subtitles, no logos, no watermarks`。血色文字、血液晕开、血雾、墨迹、烟雾、故障等效果由代码渲染成带透明通道的叠加层，覆盖在第 1 轨视频之上；字幕要升级成有动效的电影感文字，而不是画面底部的小字。
5. **每个段间转场都要有恐怖氛围音效**：建立独立 SFX 时间表，为每个桥段转场、文字出现和节奏重拍配 whoosh、低频冲击、心跳、潮湿撕裂、磁带噪声等音效，并与音乐、对白混音。

### 0.2 最终成片的三轨结构

| 轨道 | 内容 | 来源 | 中间产物 |
|---|---|---|---|
| **V1 基础画面轨** | H3 生成的各镜头片段 + 段间过渡视频，按时间线拼接、裁剪、统一规格 | MiniMax H3 FL2VA + 合成脚本 | `base_picture`（4K / 24fps / 无文字） |
| **A1 音频轨** | 全片连续 BGM + 统一音色的角色对白 + 转场/氛围 SFX + 连续环境底噪 | 音乐生成模型或合法授权曲 + 音色克隆 / H3 音频参考 + 声音设计 | `bgm.wav`、`beat_map.json`、`mix.wav`、分轨 stems |
| **V2 叠加层轨** | 血色文字、血液晕开、血红烟雾、字幕动效、片名卡、颗粒/VHS/漏光/故障等 | 代码渲染（Remotion / HyperFrames / HTML+WebGL / Canvas+GSAP 任选） | `overlay_alpha.mov`（ProRes 4444）或透明 PNG 序列 |

最终合成：`V1 + V2 + A1 → 4K MP4`。

### 0.3 工作边界与纪律

- 遵守根目录 `CLAUDE.md`：中文、目录限制、不使用 Codex、配置/缓存/临时文件都在项目内、不打印或提交密钥。
- **不得提交**：`config/compshare/config.json`、`config/hualong/`、`恐怖片素材/`、`data/`、`state/`、`logs/`、授权书、`vendor/DazhiApp/` 等（见 `.gitignore`）。
- 付费云端资源：先查实时库存/价格和余额；使用 `--yes`；任务结束确认实例 `stopped`；不得 `--keep-running`；已有成功产物不重复提交。
- `vendor/` 默认只读；若确实必须修改上游，先记录到 `docs/patches.md`，保持向后兼容。
- 修改代码前先读本文第 1 节的现状审计，避免在旧架构上直接继续打补丁。

---

## 1. 现状审计：必须先修补的问题

### 1.1 当前架构是什么

执行前必读：

- `README.md`
- `docs/film-production-pipeline.md`
- `docs/prompt-rewriter.md`
- `scripts/film_pipeline.py`
- `scripts/h3_prompt.py`
- `data/film-projects/white-gloves/project.json`（实际数据，通常不在 git 中）
- `vendor/MiniMax-H3-Cloud/plugins/minimax-h3-cloud/runtime/src/workflow.mjs`（只读核对限制）
- `vendor/AI-Film-Skills/`（若本地存在，按其规范补充分镜与 H3 提示词）

当前流水线（《白手套》）：剧本/人物建模图 → Skill 分析 → 每段 4K 首尾关键帧（火龙 GPT-Image-2.6）→ 每段 H3 提示词 → `film_pipeline.py videos` 逐段调用 `h3-cloud.mjs generate --first-frame-image --last-frame-image`（每段 2–15 秒）→ `film_pipeline.py assemble` 用 `ffmpeg -f concat` 拼接并硬切 + 2 秒黑底白字 `drawtext` 片名 → 4K 升采样输出。现有 10 段，合计 125 秒。

### 1.2 问题清单（按优先级）

| 编号 | 问题 | 当前证据 | 影响 |
|---|---|---|---|
| **P1** | 段间只有硬切，没有过渡视频 | `scripts/film_pipeline.py::cmd_assemble` 用 `-f concat` 直接拼接；无 bridge 生成逻辑 | 相邻 15 秒片段直接跳切，缺乏宣传片高级感 |
| **P2** | 段内多镜头/运镜没有结构化提示词 | `project.json` 仅见 `duration`、`prompt`、`start_prompt/end_prompt`；无 `shots[]` 字段；`cmd_videos` 只把整段 `prompt` 写入文件 | H3 不知道段内要切几次、怎么运镜、用什么转场 |
| **P3** | 音乐每段独立、前后接不上 | 每段 H3 原生音频中包含 `non_diegetic_music`；无全片 BGM、无节拍图、无音频交叉淡化 | 15 秒一段的配乐在拼接处跳变，无法对叙事卡点 |
| **P4** | 字幕/文字只有静态 ffmpeg drawtext | `make_title_clip()` 使用 `drawtext` 写“白手套 / THE WHITE GLOVES”；无字幕 cue、无动效层、无透明叠加层 | 没有恐怖片文字质感，字幕只能是底部小字，无法做血色/晕染/烟雾效果 |
| **P5** | 没有转场/氛围音效设计 | 管线中无 SFX cue 表、无混音步骤 | 转场生硬，恐怖氛围不足 |
| **P6** | 只有单层串联合成 | `cmd_assemble` 仅 concat + `scale/unsharp`；没有三轨合成、Alpha 叠加、独立混音 | 文字动效/音乐/SFX 无法无损叠加与反复调整 |
| **P7** | 数据 schema 和清单缺口 | `project.json` 无 `bridges`、`text_cues`、`sfx_cues`、`characters.voice_ref`、`music`、`timeline`；manifest 只记录 rc/elapsed/video/log | 新链路无法驱动、无法续跑、无法质检 |
| **P8** | 旧规则与新需求冲突 | `docs/film-production-pipeline.md` 与 `README.md` 规定“跨段硬切”“H3 原生音频（含配乐）必须保留”“单一镜头不拆分” | 老规则会阻止桥段/统一音乐/文字层，必须先更新 |
| **P9** | 人物音色未锁定 | `Speaker ID` 只是提示词中的文本标签；当前 `h3-cloud.mjs` CLI 只支持首帧/尾帧/参考图，不支持音频参考 | 角色前后声线可能漂移 |
| **P10** | 缺少重跑与质检门禁 | `cmd_videos` 逐段重试只处理 GPU 资源不足；无首尾帧质量、音频流、节拍误差、响度、文字 OCR 检查 | 问题成片可能直接进入最终输出 |

### 1.3 必须同步更新的旧规则

在 Agent 动手修补时，必须同步修订 `README.md` 与 `docs/film-production-pipeline.md` 中与新架构冲突的条款：

1. **“分段边界只能硬切”** → 改为：段内镜头按剧本硬切/运镜切；**段与段之间必须生成 `bridge` 过渡视频**；硬切只允许出现在段内由 H3 执行的镜头切换点。
2. **“单一镜头不得拆到两个片段”** → 保留：一个连续镜头仍不得被硬切成两半；但 `bridge` 是独立的过渡实体，可以跨越场景/时间跳转，不算拆分单一镜头。若确需拆分连续镜头，后段首帧继续复用前段尾帧同一张关键帧。
3. **“每段 H3 原生音频（含配乐）必须保留”** → 改为：**保留 H3 原生叙事内音频（对白、动作声、环境声）**；**非叙事配乐由全片统一 BGM 负责**，H3 生成时明确写 `non_diegetic_music: N/A`。最终成片仍须校验音频流存在且对白没有被静音。
4. **“两分钟全片直接由多段 H3 拼成”** → 改为：`shots（≤15s，含段内多镜头）+ bridges（2–5s，用真实尾/首帧生成）+ 统一 BGM/对白/SFX + 代码渲染文字动效层`。
5. **旧 `make_title_clip()` 的 `drawtext` 片名卡** → 弃用，改为 V2 叠加层的 Remotion/WebGL/HTML 动效标题；旧函数只可保留兼容，不得用于 v2 成片。

---

## 2. 问题 1：段间过渡视频（bridge）规范

### 2.1 生成时机与依赖

桥段必须在**相邻两个镜头片段都生成并通过质检之后**生成，不能像旧的关键帧一样提前生成：

1. 先完成片段 A、片段 B 的 H3 生成与质检；
2. 用 ffmpeg 从 **A 的实际输出 mp4** 抽取最后一张帧，从 **B 的实际输出 mp4** 抽取第一张帧；
3. 把这两张真实帧作为 H3 FL2VA 的 `--first-frame-image` 和 `--last-frame-image` 生成 bridge；
4. 如果 A 或 B 被重新生成，依赖它的 bridge 必须失效并重新生成（按上游文件哈希/版本号管理）。

**不要**直接拿火龙生成的 `s01_last.png` / `s02_first.png` 当桥段端点——它们与 H3 实际输出的尾帧/首帧会有偏差，会导致接缝跳变。

### 2.2 桥段参数

- 时长：**2–5 秒**（H3 运行时限制 2–15s；一般过渡 2–3s，重要转场 3–5s）。
- 模式：FL2VA（首帧 + 尾帧）。
- 分辨率/画幅：与主片段一致（16:9，默认 0.98MP，24fps）。
- 提示词要求：
  - 明确写出“单镜头连续过渡，无剪辑、无跳切”；
  - 写明起点画面（A 尾帧的构图、人物、光线、机位）与终点画面（B 首帧）；
  - 指定一个主运镜 + 一个主动态特效；
  - 明确 `no on-screen text, no subtitles, no logo, no watermark`；
  - `non_diegetic_music: N/A`，只写转场环境声/动作声或 `No dialogue`。
- 音频处理：bridge 原生音频可作为转场 SFX/环境声的基础；不能让它带音乐；若 A/B 有连续对白，桥段不得夹在台词中间。

### 2.3 恐怖片过渡风格菜单（按场景选择，每个桥段用一种主风格）

| 风格 | 提示词要点 | 建议时长 | 配套 SFX |
|---|---|---|---|
| 甩镜（whip pan） | `fast whip pan right/left with heavy motion blur, handheld shake, lands on next composition` | 2–3s | 风切 whoosh + 低频尾音 |
| 烟雾/黑雾吞没 | `thick dark fog/smoke rolls across the lens, hides the subject, clears to reveal next scene` | 2.5–4s | 低频 rumble + 气雾声 |
| 血液/墨迹晕开 | `dark crimson ink/blood blooms from frame edges and swallows the image, wet glossy sheen, clears` | 2.5–4s | 潮湿拉伸 + 反吸 whoosh |
| 遮挡物擦镜 | `a dark gloved hand / dark curtain / door edge wipes across the lens, motion blur, reveal next scene` | 2–3s | 布料摩擦 + 闷响 |
| 黑场/断电闪 | `lights die into black, one red flicker, emergency light fades up on the next shot` | 2–3s | 电闸咔嗒 + sub drop + 心跳 |
| 匹配穿行 | `camera pushes into darkness / through a doorway and emerges into the next scene, match cut continuity` | 3–5s | 门轴吱呀 + 深低频 |
| 速度拉丝/故障 | `speed ramp with RGB glitch, scanline tear, snaps into next shot` | 2–3s | 磁带噪声 + 数字故障 |
| 手持逼近遮挡 | `handheld push-in until a sleeve/shoulder fills frame, cut to next scene` | 2–3s | 呼吸声 + 衣料声 |

### 2.4 首尾重复帧与时间线拼接

- bridge 的首帧与 A 的尾帧、bridge 的尾帧与 B 的首帧天然存在重复帧（H3 在首尾帧附近可能不完全像素级一致，必须人工/脚本抽帧核对）。
- 拼接时采用固定规则并写入 `timeline.json`，例如：`trim bridge head_frames=1 / tail_frames=1`，或按实测重复帧数裁剪；**不得出现明显停顿或双帧闪跳**。
- 每个镜头和桥段在时间线上的起止时间必须精确到帧（24fps，1 帧 ≈ 41.67ms）。
- 全片时长预算：目标 120–130 秒。示例：10 个 shots 共约 100 秒 + 9 个 bridges × 2 秒 = 18 秒 + 片名/片尾约 2 秒 ≈ 120 秒。若原 10 段 125 秒，需缩短部分 shots 或减少总时长，不能把 9 个 3 秒桥段硬塞进 125 秒里导致超长。

### 2.5 桥段失败处理

- 首尾帧匹配差、中间出现乱跳、模型自行加字幕/音乐 → 重生成，调整提示词，最多 2–3 次；
- 仍失败时可临时用代码驱动的风格化转场（烟雾/闪烁/黑场）兜底，但必须在 `manifest` 记录“fallback”，不得静默退回硬切。

---

## 3. 问题 2：段内多镜头、运镜与转场的提示词规范

### 3.1 `project.json` 必须新增 `segments[].shots`

每个片段除原有 `duration`、`prompt`、`start_prompt`、`end_prompt` 外，必须提供结构化镜头表，例如：

```json
{
  "id": "s01",
  "kind": "shot",
  "duration": 14.0,
  "shots": [
    {
      "index": 1,
      "start": 0.0,
      "end": 4.5,
      "framing": "wide to medium, slow dolly-in",
      "action": "woman in white gloves stands at the end of a dark corridor, lifts her head",
      "camera": {
        "move": "slow dolly-in",
        "lens": "35mm",
        "speed": "slow, creeping",
        "height": "eye level"
      },
      "transition_out": { "type": "hard_cut", "at": 4.5, "note": "cut on head lift" },
      "lighting": "cold fluorescent flicker, deep shadows",
      "dialogue": "",
      "sound": "distant dripping water, low room tone"
    },
    {
      "index": 2,
      "start": 4.5,
      "end": 9.5,
      "framing": "close-up",
      "action": "a blood-stained glove slowly uncurls toward the lens",
      "camera": {
        "move": "subtle handheld shake, slow push-in",
        "lens": "50mm",
        "speed": "slow"
      },
      "transition_out": { "type": "whip_pan", "at": 9.5, "note": "whip right on movement" },
      "lighting": "red emergency light from frame left",
      "dialogue": "",
      "sound": "wet glove creak, distant heartbeat"
    }
  ]
}
```

规则：

- 每个 shot 至少包含：**景别/构图、主体动作、镜头运动（类型+速度+方向+焦段）、出点转场类型、光线/氛围、声音**。
- **一个镜头只设一个主动作、一个主动机运动**（沿用原 Skill 规则），不要堆叠多个互相冲突的运动。
- 每个片段总镜头数建议 1–3 个；15 秒内不要塞 5 个以上复杂镜头，模型容易失控。需要更多快切时拆成多个片段 + bridge。
- 片段的首尾关键帧分别描述第一个镜头的起始构图和最后一个镜头的结束构图；中间镜头的切换由提示词控制，但要通过小样测试能否稳定执行。
- 段内转场优先使用**运动衔接**：动作匹配剪辑、甩镜、前景遮挡擦除、焦点转移、灯光闪烁切、黑场切、速度变化；少用生硬的直接跳切。
- 若某段内部要求固定为**单一连续长镜头**（如推轨/环绕揭示），在 `segments[].mode` 标记 `single_take`，提示词写 `one continuous take, no cut`，并把运镜时机写清楚。

### 3.2 H3 提示词模板（每段三段式）

`scripts/film_pipeline.py` 会把 `segments[].prompt` 写入 `prompts/<sid>.txt`，因此生成前必须按以下模板重写并调用 `scripts/h3_prompt.py check` 校验格式：

```text
integrated_multimodal_description: Cinematic horror film teaser, 16:9, 24fps, realistic film texture, 14 seconds containing 3 shots.
[0.0–4.5s] Shot 1 — Wide-to-medium shot of [人物/环境]. A woman in white gloves stands at the end of a dark corridor and slowly lifts her head. Camera performs a slow dolly-in with 35mm lens at creeping speed, eye level. Cold fluorescent lights flicker slightly. Deep shadows, subtle film grain.
[4.5–9.5s] Shot 2 — Hard cut on the head lift. Close-up of a blood-stained white glove slowly uncurling toward the lens. Camera handheld with subtle shake, slow push-in, 50mm lens, shallow depth of field. Red emergency light from frame left. No lip movement.
[9.5–14.0s] Shot 3 — Whip pan right on movement, motion blur, revealing a dark doorway with a small silhouette. Camera settles into a low-angle static shot, 85mm lens, slow breathing handheld. The silhouette turns and disappears into blackness. At the end, the composition matches the provided last frame.
No on-screen text, no subtitles, no logos, no watermarks. No animated UI. One active camera movement and one main action per shot. Preserve face identity, wardrobe, props and lighting continuity across shots.
overall_soundscape: Diegetic sound only: distant water dripping, fluorescent buzz, slow footsteps, wet leather creak, a short breath near the lens. Dialogue: none.
non_diegetic_music: N/A — absolutely no background music, no score, no drum loop, no synth drone, no melody. Music will be added in post-production.
```

如果片段有台词：

- 中文台词放入 `<d>[Chinese] 台词</d>`；
- 固定使用已有 `Speaker ID`（如林默 `S1`、妻子 `S2`、刑警 `S3`），全片保持一致；
- 台词尽量短，并写在对应镜头的时间段内；
- 不要要求 H3 唱歌、不要让它写片名/字幕。

### 3.3 运镜与转场词汇表（写提示词时直接选用）

**运镜**：`slow dolly-in / dolly-out`、`tracking shot`、`crane up / down`、`handheld follow`、`Steadicam follow`、`orbit around subject`、`slow tilt up / down`、`pan left / right`、`whip pan`、`slow push-in`、`pullback reveal`、`zoom in / out`、`rack focus`、`low-angle`、`high-angle`、`over-the-shoulder`、`POV`、`one continuous take, no cut`。  
**镜头语言**：`24mm wide`、`35mm`、`50mm`、`85mm portrait`、`shallow depth of field`、`anamorphic flare`、`handheld breathing`、`creeping pace`、`easing to a stop`。  
**段内转场**：`hard cut on action`、`match cut`、`whip pan transition`、`foreground wipe (hand/curtain/door)`、`rack focus transition`、`light flicker cut`、`speed ramp`、`cut to black then cut in`。

### 3.4 提示词校验门禁

在执行付费生成前，必须逐段自动检查：

- 三段式字段齐全（`integrated_multimodal_description`、`overall_soundscape`、`non_diegetic_music`）；
- 所有 `shots` 时间区间连续、无重叠、总和等于片段 `duration`，且 `2 ≤ duration ≤ 15`；
- 每个 shot 有镜头运动和出点转场；
- 含 `no on-screen text` / `no subtitles` / `no logo` / `no watermark`；
- `non_diegetic_music` 明确写 `N/A` 或“无配乐”；
- 中文台词按 `<d>[Chinese] ...</d>` 格式；
- `duration` 与命令行 `--duration-seconds` 一致；`aspect_ratio` 为项目允许值（默认 `16:9`）；`megapixels` 在 0.2–1.0 之间。
- 若 H3 提示词来自普通剧本，先按 `docs/prompt-rewriter.md` 用 `scripts/h3_prompt.py` 检查/重写。

---

## 4. 问题 3：全片统一音乐、节奏卡点与人物音色

### 4.1 全片只生成一条连续 BGM

- 长度：覆盖全片，约 **120–130 秒**，导出 `48kHz / 24bit 或 16bit / stereo` 的 WAV。
- 风格要求举例（生成提示词模板）：

```text
Cinematic horror film teaser score, 124 seconds, 92–110 BPM, D minor, slow dread build.
0–12s: sub-bass drone, distant breathing, sparse high dissonant string harmonics.
12–40s: heartbeat pulse, low bowed strings, creeping tension, no melody.
40–75s: accelerating pulse, rising cluster strings, reversed cymbal swells, occasional metallic scrape.
75–100s: heavy low percussion, brass clusters, staccato string ostinato, climax.
100–110s: sudden drop to silence and a single sustained low note.
110–124s: deep impact and long reverb tail, no vocals.
Instrumental only, no lyrics, no spoken word. Cinematic trailer mix.
```

- 可用本地音乐生成项目（按当前环境已安装的优先）：
  - `ACE-Music/ACE-Step`（Apache-2.0，本地生成快）
  - `multimodal-art-projection/YuE`（Apache-2.0）
  - `facebookresearch/audiocraft`（MusicGen，MIT）
  - `Stability-AI/stable-audio-tools`（MIT）
  - 也可使用合法授权的现成音乐库；必须记录来源和许可。
- **如果当前环境没有可用的音乐生成模型或授权曲，不要退回让 H3 每段各配乐**。停下来向用户报告需要安装/选择哪条路线。
- 生成 2–3 个 take，选最贴合叙事结构的一条；如果无法精确控制结构，采用“**音乐先行**”：以实际选中的 BGM 的段落和节拍来反推分镜节奏，而不是强求音乐完全服从旧分镜。

### 4.2 H3 音频策略（保留叙事内音频，关闭非叙事配乐）

- 每段 H3 提示词都写 `non_diegetic_music: N/A — no background music, no score...`，`overall_soundscape` 只写现场声、动作声、呼吸、环境音、对白。
- H3 不写声音字段也会自行生成“猜测的音频”，所以该约束必须在提示词中显式写入，并在每段生成后抽检：
  - 用听感/波形/频谱检查是否残留明显配乐；若残余，重生成并增强“no music”描述，或更换提示词模板。
- 保留 H3 原生对白/环境声/动作声（修改旧规则后的“保留叙事内音频”）；不要整段替换 H3 混音为纯外部音频，除非走“外部 TTS + 口型同步”路线且已获用户确认。

### 4.3 节拍图与叙事卡点

1. 用 `librosa`（ISC）、`aubio`（GPL-3.0）或 `madmom` 分析 BGM，输出 `audio/beat_map.json`，至少包含：

```json
{
  "source": "audio/bgm.wav",
  "duration_seconds": 124.0,
  "bpm": 98.0,
  "beats": [0.0, 0.612, 1.224, "..."],
  "downbeats": [0.0, 2.449, 4.898, "..."],
  "sections": [
    { "name": "intro", "start": 0.0, "end": 12.0, "intensity": 0.2 },
    { "name": "build", "start": 12.0, "end": 40.0, "intensity": 0.4 },
    { "name": "escalation", "start": 40.0, "end": 75.0, "intensity": 0.7 },
    { "name": "climax", "start": 75.0, "end": 100.0, "intensity": 1.0 },
    { "name": "drop", "start": 100.0, "end": 110.0, "intensity": 0.1 },
    { "name": "resolve", "start": 110.0, "end": 124.0, "intensity": 0.6 }
  ]
}
```

2. 生成 `timeline.json`：把每个 shot、bridge、text cue、SFX cue 映射到时间线，并标注所对齐的节拍/小节。规则：
   - 关键切点、bridge 起点/终点、片名出现点、重拍冲击对齐 `downbeats` 或 `beats`；
   - 非关键切点允许在相邻拍点内；统一目标：关键事件误差 ≤ 1 帧（24fps 约 42ms），一般切点 ≤ 2 帧；
   - 若原片段时长不匹配，在合成阶段按节拍裁剪首尾（保留对白完整性），不要大幅变速破坏口型（必要时 ≤ 3–5%）；
   - 对白落在音乐较弱或留白处；对白期间 BGM 自动 ducking（约 -6 至 -10 dB，按听感调整）；
   - 转场 bridge 与 SFX 一起卡在拍点/乐句切换处；
   - 文字动效的出现/消失帧对齐拍点或音效 hit。

### 4.4 人物声线一致

**不能只靠 `Speaker ID` 文本标签**，它不保证跨片段音色一致。按以下顺序选择和验证：

- **路线 A（优先验证，改动较小）：H3 音频参考**
  - 本地 H3 的社区 ComfyUI 节点（如 `ComfyUI_MiniMax_H3_Extender` 的 Ref2VA 工作流）支持最多 3 个独立音频参考 / 3 个视频+音频参考。
  - 每名角色准备 1 段干净参考音（5–10 秒，无音乐、无混响、正常语速、同一语言）；所有该角色片段复用同一参考音，加固定 Speaker ID 和固定声音描述。
  - **重要**：当前 `vendor/MiniMax-H3-Cloud` 的 `h3-cloud.mjs` CLI 只接受首帧/尾帧/参考图，不支持音频参考。若要使用路线 A，必须走 ComfyUI 自定义工作流或扩展本地插件，并把改动记录在文档中；在没有实现前不得假装 CLI 支持。
- **路线 B（更可控，需改流程）：统一音色 TTS + 口型同步**
  - 用音色克隆 TTS 为每个角色一次性生成全部台词，同一角色始终使用同一参考音频：如 `QwenAudio/CosyVoice`（Apache-2.0）、`SWivid/F5-TTS`（MIT）、`RVC-Boss/GPT-SoVITS`、`fishaudio/fish-speech`、`index-tts/index-tts`（后两者许可需核查）。
  - 用口型同步模型匹配画面：`bytedance/LatentSync`（Apache-2.0）、`TMElyralab/MuseTalk`（MIT）、`OpenTalker/video-retalking`、`Rudrabha/Wav2Lip`。保留 H3 的环境声/Foley 轨道，替换对白轨；这属于架构规则变更，必须在文档和用户确认中明确。
- **音色质检**：对同角色各段对白与参考音计算说话人嵌入相似度（如 SpeechBrain/pyannote/Resemblyzer），记录到 `qc_report.json`；初始建议阈值 ≥ 0.80（按实际模型校准），明显低于同角色基线的重生成或切换路线。

### 4.5 混音与母带

至少分为 5 条子轨再合并：
1. H3 叙事内音频（对白/动作/环境，已去音乐）
2. 统一角色对白（若走外部 TTS 路线）
3. 全片 BGM（一条连续母带）
4. 连续环境底噪（雨/风/房间 tone，贯穿所有切点，接缝处淡化 5–10 帧）
5. 转场 SFX / 冲击音 / 文本 hit 音效

要求：48kHz stereo；接缝无爆音、无突然音量塌陷；对白清晰；BGM 与对白 ducking；最终网络成片建议约 `-14 LUFS ±1`、真峰值 ≤ `-1 dBTP`（按用户交付标准可调整）；输出 `mix.wav` 与分轨 `stems/`。

---

## 5. 问题 4：字幕 → 恐怖文字动效（V2 叠加层）

### 5.1 核心要求

- 所有屏幕文字（片名、宣传语、关键台词、普通对白字幕、地点时间、片尾）统一来自 `text_cues.json`（可由 `subtitles.srt` + 剧本文本生成），**禁止让 H3 生成任何文字**。
- 字幕不再只是底部小字：**关键台词/宣传语/片名要做成有电影感、恐怖质感的动态文字**；普通对白也要有设计感、有入场/退场动效和可读性。
- 文字/动效是独立透明层，叠加在 V1 上，可单独重渲染，不影响 H3 底片。

### 5.2 `text_cues.json` 字段示例

```json
[
  {
    "id": "t01",
    "text": "白手套",
    "kind": "title",
    "start": 12.0,
    "end": 15.2,
    "source": "title",
    "style": {
      "effect": "blood_bleed_serif",
      "font": "Noto Serif SC",
      "color": "#8B0000",
      "animation": "mask_reveal + ink_diffuse + slight_flicker",
      "texture": "film_grain + wet_specular",
      "position": "center"
    },
    "beat": "downbeat_4",
    "sfx": "sfx/title_hit.wav"
  },
  {
    "id": "t02",
    "text": "她从来没有离开过这间屋子",
    "kind": "key_line",
    "start": 32.0,
    "end": 35.5,
    "source": "dialogue_key",
    "style": {
      "effect": "smoke_and_blood_dissolve",
      "animation": "per_word_bloom + crimson_glow",
      "position": "center_lower"
    },
    "sfx": "sfx/whisper_layer.wav"
  }
]
```

规则：
- `kind` 至少分：`title`、`key_line`（关键台词/宣传语）、`dialogue`（普通对白）、`location_time`、`credit`。
- 文字必须与剧本逐字一致，不能有错字/乱码；中文显示时长按阅读速度设置（建议每秒 3–5 字，关键句 1.5–3 秒）。
- 文字不能遮挡关键表演或超出安全区域；4K 下字体渲染保持矢量/2x 超采样。
- 字体必须使用明确许可的开源/已授权字体（如思源宋体/Noto Serif SC、思源黑体等），并随项目记录许可；不要用来源不明字体。

### 5.3 恐怖文字效果设计方向

| 效果 | 视觉表现 | 实现建议 |
|---|---|---|
| **血色渲染文字** | 暗红到深黑渐变、湿润高光、粗糙/颗粒边缘，像干涸或未干的血 | WebGL/Canvas：文字 SDF + 噪声 + 法线高光 + 颗粒；SVG filter（`feTurbulence` + `feDisplacementMap`）快速原型 |
| **血红烟雾文字** | 红色/黑红色烟雾从字面溢出、流动、吞没边缘 | WebGL 片元着色器：文字遮罩 + fbm/curl noise 域扭曲 + 阈值溶解；可参考 `PavelDoGreat/WebGL-Fluid-Simulation` 的流体思想 |
| **血液逐渐晕开 / 渗开** | 文字边缘先出现红色湿润边，再沿纤维/纸面缓慢扩散、滴落 | SDF 距离场 + 各向异性噪声阈值动画 + 垂直方向重力/粒子滴落；或 Canvas 粒子 + 模糊叠加 |
| **烟雾/墨迹揭示片名** | 黑烟散去露出大字，或墨迹从字心向外扩散 | 动态阈值 + 噪声位移 + 透明度蒙版；可叠加 `@remotion/lottie` / Lottie 装饰 |
| **故障/闪红/胶片质感** | RGB 分离、扫描线、VHS 磁带噪声、划痕、漏光、颗粒 | React/SVG/CSS 或 WebGL 叠加；可参考 `dmitrykurash/vhs-productions`、`Remocn` 的 `rgb-glitch-text`/`crt-screen`/`grain-dissolve` |
| **打字机/逐字浮现/字距拉开** | 关键台词逐字出现、呼吸感闪烁、悬停 | 帧驱动逐字符 reveal；`interpolate`/`spring` 或 GSAP timeline；保持每个字在固定帧时间点可控 |

### 5.4 推荐技术实现（不强行绑定 Remotion）

- 任选一个代码渲染方案，但必须满足：**帧驱动可确定性复现、透明背景、输出 4K/24fps、可独立重渲染**。
- 推荐选项：
  - **HTML/WebGL/Canvas/GSAP + 无头 Chromium 逐帧截帧**（自由度高，适合写血色烟雾 shader）；
  - **Remotion**（React 组件、`useCurrentFrame`/`interpolate`/`spring`、`@remotion/captions`/`@remotion/lottie` 方便叠字幕与时间线）；
  - **HyperFrames**（HTML/CSS/GSAP + 无头 Chrome 渲染，`heygen-com/hyperframes`）；
  - 复用社区组件：`Remocn/remocn`（`serif-rise`、`ember-burn`、`ghost-complete`、`fog-rise`、`ink-bloom`、`rgb-glitch-text`、`crt-screen` 等，MIT）、`av/remotion-bits`、`dmitrykurash/vhs-productions`。
- 渲染输出：
  - 4K 24fps，**ProRes 4444（带 Alpha）** 或透明 PNG 序列 + ffmpeg 编码；
  - 建议先做 1080p 小样审片，确认后再出 4K；
  - 透明背景必须实测（alpha 通道正确，无黑底）；
  - 合成方式：`ffmpeg overlay`（`format=auto`，`overlay=0:0`）或 Remotion/HyperFrames 的 `OffthreadVideo`/`<video>` + 透明层；不要重新用 `drawtext`。
- 图层顺序建议：V1 基础画面 → 调色/暗角 → 胶片颗粒/VHS/漏光 → V2 文字与血雾/墨迹动效 → 最终整体轻颗粒/暗角（避免把文字洗脏）。

### 5.5 H3 无字底片约束

所有 H3 提示词（shots 与 bridges）必须包含：
`no on-screen text, no captions, no subtitles, no logos, no watermarks, no overlay graphics.`
并在构图时给文字层留出空间（暗部、墙面、黑场、天空、地面等），不要让主体占满整个画面。若 H3 输出出现乱码/伪文字，该段重生成。

---

## 6. 问题 5：转场与恐怖氛围音效

### 6.1 SFX 时间表

新增 `sfx_cues.json`，至少包含：

```json
[
  {
    "id": "sfx_b01",
    "event": "bridge",
    "ref": "b01",
    "start": 14.6,
    "duration": 2.4,
    "type": "whip_whoosh_with_sub_drop",
    "level_db": -6,
    "fade_in": 0.05,
    "fade_out": 0.4,
    "source": "sfx/whip_whoosh_01.wav",
    "license": "self-generated / CC0 / licensed"
  },
  {
    "id": "sfx_t01",
    "event": "text_hit",
    "ref": "t01",
    "start": 12.0,
    "duration": 1.8,
    "type": "deep_boom_reverse_cymbal",
    "level_db": -4,
    "source": "sfx/boom_01.wav",
    "license": "self-generated"
  }
]
```

### 6.2 恐怖片音效库与用法

- **基础环境**：低频 drone、房间 tone、雨声、风声、远处滴水/金属吱呀、电流嗡鸣——全片连续铺底，保证切镜时空间感不断。
- **转场音效**：与 bridge 风格绑定（见 2.3 表）：whoosh、布料摩擦、湿滑拉伸、低频 sub drop、反向呼吸、磁带噪声、电闸咔哒、门轴。
- **文字/标题音效**：反向镲片渐强 + 重击（riser + hit）、心跳、耳语、玻璃/金属刮擦、flanging 尾音；文字出现瞬间对齐 hit 帧。
- **节奏增强**：低沉脉冲、心跳、ticking、弦乐泛音；音量让位于对白。
- **来源**：可使用 H3 bridge 原生动作/环境声作为底层，再叠加独立 SFX；也可用合法音效库或本地音频生成模型生成，必须记录来源与许可。
- 规则：每个桥段至少 1 个主转场 SFX；重要文字/片名至少 1 个 hit；不要每个镜头都堆满音效；对白出现时自动避让；避免削波和跳变。

### 6.3 音频同步要求

- SFX 起止帧与 bridge/文字/切点对齐到帧；与 BGM 的节拍对齐；
- 所有 SFX 与对白/BGM 一起进入 `mix.wav`；
- 检查峰值、响度、接缝处波形连续性；
- 不能因为加 SFX 静音或覆盖 H3 原生对白（如果保留原生对白）。

---

## 7. 新架构 v2 总设计

### 7.1 数据流

```text
剧本 + 人物建模图 + 素材
        │
        ├─[1] 分镜与提示词规划：storyboard v2
        │       segments（shots[] 内含运镜/段内转场/台词）
        │       bridges（from/to、风格、时长、SFX）
        │       text_cues（字幕→文字动效）
        │       sfx_cues、characters（voice_ref）
        │
        ├─[2] 全片统一 BGM（120–130s）→ beat_map.json
        │       同时准备每角色 voice_ref
        │
        ├─[3] 4K 首尾关键帧（仅 shots 需要；bridges 稍后取真实帧）
        │
        ├─[4] H3 生成 shots（2–15s，无文字、无非叙事配乐，含段内镜头/运镜）
        │
        ├─[5] 从实际 shots 抽取 A 尾帧 / B 首帧
        │       → H3 FL2VA 生成 bridges（2–5s，高级运镜转场）
        │
        ├─[6] 逐段/逐桥质检（时长、画幅、音轨、首尾帧、无文字、无残留配乐）
        │
        ├─[7] 组装 V1 基础画面（shots + bridges，处理重复首尾帧）
        │
        ├─[8] 代码渲染 V2 透明层（字幕/血色/烟雾/晕开动效 + 颗粒/VHS）
        │
        ├─[9] 生成/选定 SFX 与混音 A1（BGM + 对白 + SFX + 环境底噪）
        │
        └─[10] V1 + V2 + A1 → 4K MP4 → 全项质检 → 报告/画布
```

### 7.2 建议目录布局（`data/film-projects/white-gloves/`）

```text
white-gloves/
├── project.json                  # 升级为 schema_version=2（保留兼容字段）
├── storyboard.v2.json            # 若拆分独立文件，则可选
├── keyframes/                    # shots 的首尾关键帧
├── prompts/                      # s01.txt、b01.txt 等
├── clips/<sid>/                  # H3 shots 输出
├── bridges/<bid>/                # H3 bridge 输出
├── frames/boundaries/            # s01_last.png、s02_first.png 等真实边界帧
├── audio/
│   ├── bgm.wav
│   ├── beat_map.json
│   ├── voice/<speaker>_ref.wav
│   ├── sfx/
│   └── mix.wav / stems/
├── text/
│   ├── text_cues.json
│   ├── subtitles.srt             # 可选源
│   └── overlay/                  # 渲染工程源码 + overlay_alpha.mov / png 序列
├── timeline.json
├── output/
│   ├── white-gloves-4k-v2.mp4
│   └── qc_report.json
└── manifests/                    # 每步 manifest 与哈希
```

### 7.3 `project.json` v2 最低字段

```json
{
  "schema_version": 2,
  "id": "white-gloves",
  "title": "白手套",
  "format": {
    "width": 3840, "height": 2160, "fps": 24,
    "target_duration_seconds": 125,
    "loudness_lufs": -14.0, "true_peak_dbtp": -1.0
  },
  "characters": {
    "S1": {
      "name": "林默", "speaker_id": "S1",
      "voice_ref": "audio/voice/S1_ref.wav",
      "voice_mode": "h3_audio_ref_or_external_tts",
      "voice_desc": "低沉、克制、略带沙哑的成年男性中文声线"
    }
  },
  "music": {
    "mode": "single_continuous_track",
    "duration_seconds": 125,
    "prompt": "horror trailer score, ...",
    "master": "audio/bgm.wav",
    "beat_map": "audio/beat_map.json",
    "sections": [
      { "name": "intro", "start": 0, "end": 12, "intensity": 0.2 },
      { "name": "climax", "start": 75, "end": 100, "intensity": 1.0 }
    ]
  },
  "segments": [
    {
      "id": "s01", "kind": "shot", "mode": "multi_shot", "duration": 12.0,
      "keyframes": { "first": "keyframes/s01_first.png", "last": "keyframes/s01_last.png" },
      "prompt_file": "prompts/s01.txt",
      "shots": [ "…见 3.1 结构…" ],
      "refs": { "start": ["..."], "end": ["..."] },
      "audio_policy": { "keep_diegetic": true, "non_diegetic_music": "N/A" }
    }
  ],
  "bridges": [
    {
      "id": "b01", "from": "s01", "to": "s02",
      "duration": 2.5, "style": "whip_pan",
      "first_frame": "frames/boundaries/s01_last.png",
      "last_frame": "frames/boundaries/s02_first.png",
      "prompt_file": "prompts/b01.txt",
      "sfx": "audio/sfx/b01_whoosh.wav",
      "trim": { "head_frames": 1, "tail_frames": 1 }
    }
  ],
  "text_cues": [ "…见 5.2…" ],
  "sfx_cues": [ "…见 6.1…" ],
  "timeline": {
    "units": [
      { "id": "s01", "kind": "shot", "start": 0.0, "end": 12.0 },
      { "id": "b01", "kind": "bridge", "start": 12.0, "end": 14.5 },
      { "id": "s02", "kind": "shot", "start": 14.5, "end": 27.0 }
    ],
    "beat_map": "audio/beat_map.json"
  },
  "render": {
    "base_picture": "output/base_picture.mp4",
    "overlay": "text/overlay/overlay_alpha.mov",
    "audio_mix": "audio/mix.wav",
    "final": "output/white-gloves-4k-v2.mp4"
  }
}
```

字段名可按实现微调，但语义必须齐全；`validate` 子命令必须校验新增结构，而不是只看旧字段。

### 7.4 需要修改/新增的代码入口

在现有 `scripts/film_pipeline.py` 基础上扩展或新增脚本（保持旧命令兼容，推荐新增 v2 子命令）：

- `validate`：校验 `project.json` v2、shots 时间连续、bridge 依赖、text/sfx cue、H3 限制（2–15s、0.2–1MP）。
- `music`：生成/登记 BGM，分析 `beat_map.json`。
- `keyframes`：为 shots 生成 4K 首尾关键帧（保留现有逻辑，输出 v2 manifest）。
- `videos`：生成 shots（使用 `shots[]` 重新生成 prompt、写 `prompts/<sid>.txt`、调用 H3、检查时长/音频/无字/无音乐、支持 resume 与按哈希失效）。
- `bridges`：抽取实际边界帧、生成 bridge、质检、维护依赖关系。
- `assemble-base`：按 `timeline.json` 拼接 shots + bridges，处理重复首帧/尾帧、统一 4K/24fps/48kHz，输出无字无音乐基础画面。
- `textfx`：由 `text_cues.json` 驱动代码渲染透明叠加层（Remotion/HyperFrames/HTML+WebGL 任选）。
- `mix`：合并 BGM、对白、SFX、环境底噪，输出 `mix.wav` 与 stems。
- `compose`：V1 + V2 + A1 合成最终 4K MP4。
- `qc`：自动检查并输出 `qc_report.json`。

不要再把 `cmd_assemble` 里的 `ffmpeg -f concat` 当成最终成片步骤；它最多作为片段预览/粗剪辅助。

---

## 8. 执行流程（Agent 必须按顺序执行，不得跳步）

### Step 0：审计与准备
- 读本文、`CLAUDE.md`、`README.md`、`docs/film-production-pipeline.md`、`scripts/film_pipeline.py`、`data/film-projects/white-gloves/project.json`。
- 检查 `git status`，确认当前工作区；备份旧 `project.json`（如 `project.v1.bak.json`）和旧成片；绝不覆盖旧成片。
- 检查云实例状态、余额、实时价格；编写修改计划与时间/费用估算；确认没有其他实验线被影响（遵守共享机器规则）。
- 如发现缺少 `data/` 或 `project.json`，先在项目实际根目录确认，不凭空生成假数据。

### Step 1：修补架构与文档
- 更新 `project.json` 为 v2 schema；补全所有 `shots[]`、`bridges[]`、`text_cues[]`、`sfx_cues[]`、`characters`、`music`、`timeline`。
- 修改/新增 `scripts/film_pipeline.py` 或 v2 脚本；新增验证器与 manifest。
- 更新 `README.md`、`docs/film-production-pipeline.md`，消除与第 1.3 节冲突的旧规则；新增架构与 v2 命令说明。
- 本地单元测试/干跑 `validate`：必须能在不调用付费 H3 的情况下通过。

### Step 2：BGM 与声音前置
- 生成/选定一条 120–130 秒连续 BGM（或先出 30 秒测试）。
- 产出 `audio/bgm.wav`、`audio/beat_map.json`、叙事段落表，供后续分镜裁剪和文字/SFX 卡点引用。
- 确认角色 `voice_ref`；若走 H3 音频参考或外部 TTS+口型同步，先做小样验证；不要等到全片生成完才发现路线不可行。

### Step 3：关键帧与 H3 shots
- 按 `shots[]` 生成 4K 首尾关键帧（保留 `--resume`，控制并发生成费用）。
- 生成每段 H3 提示词并校验；逐段调用 `h3-cloud.mjs`。
- 每段生成后立即做门禁：2–15s、16:9、24fps、音轨存在、无明显配乐残留、无文字/水印、首尾帧方向正确、无严重崩坏。失败重试/重写。
- 记录每段 manifest（文件路径、哈希、prompt、参数、耗时、是否通过）。

### Step 4：真实边界帧与 bridges
- 对全部通过的 shots 抽取尾帧/首帧；保存到 `frames/boundaries/`；记录来源文件及抽帧帧号。
- 为每对相邻 shots 生成 bridge（2–5s），提示词必须包含运镜/转场、无文字、无配乐；生成后做首尾匹配和中间质量检查。
- 如果 shot 重生成，删除/失效所有依赖 bridge 并重跑本步。

### Step 5：V1 基础画面拼接
- 按 `timeline.json` 排列 shots + bridges，处理重复边界帧，统一到 3840×2160 / 24fps / 48kHz；导出 `base_picture.mp4`（保留 H3 叙事内音频轨道或单独导出 dry audio）。
- 抽帧检查每个桥段接缝无跳变、无黑帧异常、无字幕/水印。

### Step 6：V2 文字与恐怖动效叠加层
- 根据 `text_cues.json` 写/生成渲染工程（Remotion / HyperFrames / HTML+WebGL/Canvas+GSAP 任选），实现血色渲染、血液晕开、血红烟雾、字幕动效、片名卡、颗粒/VHS 等。
- 先渲染 1080p 小样，抽帧检查字形、中文、透明度、边缘、可读性；通过后渲染 4K 24fps `overlay_alpha.mov`（ProRes 4444）或透明 PNG 序列。
- 验证 overlay 的 alpha 正确、无黑底、时长与 timeline 一致。

### Step 7：SFX 与 A1 混音
- 按 `sfx_cues.json` 生成/收集每个 bridge 转场、文字 hit、氛围音效；记录许可。
- 生成/整理对白（保留 H3 叙事内音频或统一 TTS + 口型同步），做 ducking、响度归一、接缝淡化、环境底噪铺底。
- 输出 `audio/mix.wav` 与 stems；检查与 `beat_map.json` 的节拍对齐。

### Step 8：最终合成与全项质检
- 合成 `V1 + V2 + A1 → output/white-gloves-4k-v2.mp4`（H.264 或 H.265 4K，AAC 48kHz stereo，faststart）。
- 运行 `qc`，输出 `qc_report.json`；抽帧人工复核关键节点（开头、每个 bridge、每个文字动效、片名、结尾）。
- 若需要画布展示，按 `docs/dazhi-web.md` 与 `scripts/canvas_upload.py` 上传新版关键帧/片段/成片并记录；保留旧节点或按用户要求更新。
- 确认云实例 `stopped`；清理 `tmp/`；不提交密钥/大文件。

### Step 9：交付报告
必须用中文报告：
1. 修正了哪些架构问题（对应 P1–P10）；
2. 改了哪些文件、新增哪些脚本/ schema/文档；
3. 各阶段产物路径与成片路径；
4. 质检结果（时长、分辨率、fps、音轨、响度、bridge 数、文字层、SFX、音色相似度、节拍误差）；
5. 云端耗时/费用估算与实际使用情况；
6. 仍未解决的风险/需要用户确认的事项。

---

## 9. 验收标准与自检清单

### 9.1 硬性验收（全部通过才算完成）

- [ ] `project.json` 为 v2，包含所有 shots、bridges、text_cues、sfx_cues、characters.voice_ref、music、timeline、render。
- [ ] 所有 H3 片段时长 2–15 秒、16:9、24fps；prompt 具备三段式字段、段内镜头表、运镜、段内转场、无文字、无非叙事配乐。
- [ ] 每两个相邻 shots 之间存在一条 bridge；bridge 2–5 秒，确实由 A 成片真实尾帧 + B 成片真实首帧生成；无直接硬切；接缝无明显跳帧/停顿。
- [ ] 全片仅一条连续 BGM；H3 输出中没有明显独立配乐；BGM 与叙事/镜头/转场/文字卡点对应；`beat_map.json` 与 `timeline.json` 可追溯。
- [ ] 角色音色一致：同一角色全片采用同一参考音/语音路线；附音色相似度质检结果。
- [ ] 成片中所有文字来自 V2 代码叠加层，无 H3 生成文字/乱码/水印；片名和关键台词具备血色/烟雾/晕开等恐怖动效，不是底部静态小字。
- [ ] 每个 bridge 转场有对应 SFX；恐怖氛围音效已混入 A1；无削波。
- [ ] 三轨结构落实：V1 基础画面、A1 音频混音、V2 透明叠加层均可独立导出并重新合成。
- [ ] 最终成片：4K（3840×2160 或项目约定尺寸）、24fps、约 120–130 秒（或用户确认时长）、有音轨、H.264/H.265 + AAC 48kHz stereo、faststart；响度/真峰值达标（默认 -14 LUFS ±1 / -1 dBTP）。
- [ ] 旧成片/原始素材未被覆盖；tmp 清理；云实例 `stopped`；没有密钥/敏感文件进入 git。
- [ ] README 与 docs 已同步新架构，旧“硬切/保留配乐/静态 drawtext”规则已明确废止或修正。

### 9.2 自动质检建议

- `ffprobe`：时长、分辨率、fps、音视频流、采样率、声道、码率；
- 抽帧脚本：首帧/尾帧对比、黑帧检测、桥段首尾差异、文字层透明度；
- 音频：`ffmpeg loudnorm` 分析、峰值检测、接缝波形检查、节拍对齐误差（`librosa` 对比 cue 时间）；
- 文本：对 H3 输出做 OCR 抽查无文字；对 V2 overlay 做目标文字核对（人工抽帧 + 必要 OCR）；
- 音色：说话人嵌入余弦相似度；
- 文件哈希/manifest：确认每个产物可追溯，重跑时能复用或失效。

---

## 10. 参考项目与实现线索（非强制绑定）

- 代码驱动视频/HTML 渲染：`heygen-com/hyperframes`、`alchaincyf/huashu-motion`、`nexu-io/openmotion`、`browser-use/video-use`、`bangtutorial/bang-motion`、`remotion-dev/remotion`。
- 文字动效/字幕：`Remocn/remocn`（血色/烟雾/墨迹相关组件多，MIT）、`av/remotion-bits`、`RenderComp/free-remotion-templates`、`haidrrrry/claude-remotion-skill`、`remotion-dev/skills`、`remotion-dev/template-tiktok`、`iart-ai/kinetic-typography-skills`、`DanteAlighieri13210914/pv-tool`。
- 复古/恐怖质感：`dmitrykurash/vhs-productions`（VHS/CRT/胶片颗粒/漏光/故障，MIT，React + Remotion 可参考）、`ntsc-rs/ntsc-rs`（VHS 模拟，许可需核查）。
- 流体/文字扭曲参考：`PavelDoGreat/WebGL-Fluid-Simulation`（MIT）、`michaelbrusegard/WebGL-Fluid-Enhanced`、`bradley/Blotter`、`codrops/TextDistortionEffects`。
- 音乐/音频：`ACE-Music/ACE-Step`、`multimodal-art-projection/YuE`、`facebookresearch/audiocraft`、`Stability-AI/stable-audio-tools`、`librosa/librosa`、`aubio/aubio`、`CPJKU/madmom`。
- 音色/口型：`QwenAudio/CosyVoice`、`SWivid/F5-TTS`、`RVC-Boss/GPT-SoVITS`、`bytedance/LatentSync`、`TMElyralab/MuseTalk`、`OpenTalker/video-retalking`、`Rudrabha/Wav2Lip`。
- H3 社区续写/音频参考（需确认许可与版本）：`tritant/ComfyUI_MiniMax_H3_Extender`、`NikoDemon80/ComfyUI-H3-Motion-Context`、`seitanism/ComfyUI-H3-Motion-Context-MultiRef`、`alinuo666/ComfyUI-Banzhang-All`、`ComfyUI-H3-Motion-Context` 生态。

> 使用第三方组件/模型前，逐一核查 LICENSE（商用/再分发限制）、版本兼容性和对现有 `vendor/` 的影响；不要盲目引入大体积权重或改变全局环境。

---

## 11. 最后提醒

- 这份文档的目标不是“再生成 10 个 15 秒视频”，而是把**生成（shots + bridges）→ 统一音乐/音色/SFX → 代码文字动效叠加 → 4K 合成与质检**变成一条可重复运行的生产线。
- 先修架构，再跑全片；每一步留 manifest 与质检门禁；任何失败都可从断点续跑，不浪费云 GPU 费用。
- 不要在 H3 画面里生成任何文字；不要让 H3 决定全片配乐；不要用硬切代替段间过渡；不要省略转场音效。
