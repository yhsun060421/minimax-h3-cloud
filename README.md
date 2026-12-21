<div align="center">

<img src="docs/assets/hero.svg" alt="MiniMax H3 Video Agent" width="100%"/>

# MiniMax H3 Video Agent · 白手套

**从剧本到成片的一条龙 AI 影视生产 Agent 仓库**

[![Version](https://img.shields.io/badge/version-2.0-22D3EE?style=for-the-badge&labelColor=0B1324)](https://github.com/yhsun060421/minimax-h3-cloud/releases/tag/v2.0)
[![Video Agent](https://img.shields.io/badge/Video-Agent-818CF8?style=for-the-badge&labelColor=0B1324)](#-整体架构)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white&labelColor=0B1324)](requirements-film-v2.txt)
[![Node](https://img.shields.io/badge/Node.js-18%2B-339933?style=for-the-badge&logo=node.js&logoColor=white&labelColor=0B1324)](#-快速开始)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-required-007808?style=for-the-badge&logo=ffmpeg&logoColor=white&labelColor=0B1324)](#-快速开始)
[![Repo](https://img.shields.io/badge/GitHub-Private-111827?style=for-the-badge&logo=github&labelColor=0B1324)](https://github.com/yhsun060421/minimax-h3-cloud)
[![Status](https://img.shields.io/badge/QC-INCOMPLETE%20(manual%20pending)-F59E0B?style=for-the-badge&labelColor=0B1324)](#-质检与交付诚实性)

**自然语言驱动** · **Skill 内化** · **H3 官方提示词** · **云端生成** · **三轨后期** · **实测 QC**

</div>

---

## 📑 目录

- [✨ 项目简介](#-项目简介)
- [🏗️ 整体架构](#-整体架构)
- [🧭 提示词与迭代优化路径](#-提示词与迭代优化路径)
- [⚡ 快速开始](#-快速开始)
- [🗣️ 用自然语言驱动 Agent](#️-用自然语言驱动-agent)
- [🔑 配置与 API Key 填写位置](#-配置与-api-key-填写位置)
- [🧰 脚本与流水线](#-脚本与流水线)
- [📦 最终交付（V5）](#-最终交付v5)
- [🧪 质检与交付诚实性](#-质检与交付诚实性)
- [📁 仓库结构](#-仓库结构)
- [🔐 安全与隐私](#-安全与隐私)
- [📚 文档与致谢](#-文档与致谢)

---

## ✨ 项目简介

**MiniMax H3 Video Agent** 是一个面向长视频/短片生产的本地 Agent 仓库：输入剧本、分镜或一句自然语言需求，Agent 按内化的影视 Skill 完成

> **获取提示词和剧本 → 运行 Skill → 构建 MiniMax 提示词 → 生成 → 制作特效/声音/字幕 → 质检 → 交付成片**

仓库已轻量化为**纯视频 Agent**：

- ❌ 不包含网页、画布、Tailscale 或大智创作平台运行代码；
- ✅ 只保留剧本到成片的 Agent 工作流、提示词重写器、云端生成插件、后期脚本与文档；
- ✅ 通用 Agent（如 **Claude Code**）在仓库根目录用**自然语言**即可驱动全流程；
- ✅ 所有 API Key 只存在 gitignored 配置或环境变量，仓库只提供模板和填写位置；
- ✅ 最终交付版本为 **V5 refcut**（《白手套》720P 16:9 134.83s），V1–V4 旧数据已清理。

### 核心能力

| 能力 | 说明 |
|---|---|
| 🎬 **剧本结构化** | 剧本/分镜 → 镜头表（时间区间、景别、主运镜、焦段、轴线、焦点、出点转场） |
| 🧠 **Skill 内化** | ai-film-router、h3-script-video-prompter、h3-prompt-writing、导演/摄影规则、neoimage 提示词引擎、sound skill 已内化 |
| 🧾 **H3 官方提示词** | 三字段 / Ref2VA 六段格式；禁字、禁水印、禁非叙事音乐；自动校验 |
| ☁️ **双视频后端** | MiniMax H3（优云智算，自动开关机）+ HappyWan official（火龙 API，720P 16:9） |
| 🌉 **真实首尾帧桥段** | 相邻叙事段之间用真实尾帧→首帧 FL2VA 桥段，端点 SHA256 溯源 |
| 🎙️ **统一配音** | 豆包语音合成 3.0，固定角色声线，情绪 Inline Tag + instructions，全部语音配字幕 |
| 🎵 **原创配乐与 SFX** | 连续 BGM（小提琴/大提琴/钢琴/胡琴等真实 CC0 素材）+ 独立 SFX + 环境底噪，48kHz / -14 LUFS |
| ✒️ **Ink V3 Hero 透明字效** | GPU 着色器逐字动效、重点词异字体/异色/放大、墨迹侵蚀、片边雾/灰烬，ProRes 4444 Alpha |
| 🎞️ **帧精确剪辑** | EDL 剪除/裁剪/xfade/acrossfade/慢放/黑场；参考风格双语字幕；片尾替换与 BGM 戛然而止 |
| ✅ **实测 QC** | 帧数/分辨率/响度/真峰值/字幕/音轨/重叠检查；人工听审与 OCR 等保持 `pending` |

---

## 🏗️ 整体架构

<img src="docs/assets/architecture-v2.svg" alt="Video Agent Architecture" width="100%"/>

### 六个阶段

```mermaid
flowchart LR
    A["① 获取提示词和剧本<br/>DOCX / PDF / 分镜 / 参考图 / 自然语言"] --> B["② 运行 Skill<br/>路由 · 镜头表 · 导演规则 · 关键帧提示词"]
    B --> C["③ 构建 MiniMax 提示词<br/>H3 三字段 / Ref2VA · 禁字禁乐 · 一致性约束"]
    C --> D["④ 生成<br/>关键帧 · MiniMax H3 / HappyWan · 真实首尾帧桥段"]
    D --> E["⑤ 制作特效与声音<br/>剪辑调色 · 豆包 TTS · 真实 BGM/SFX · Ink V3 Hero"]
    E --> F["⑥ QC 与交付<br/>自动检查 + 人工 pending · manifest · 最终 MP4"]
    G["Claude Code / 通用 Agent · 自然语言编排"] -.-> A
    G -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
    G -.-> F
```

<details>
<summary><b>展开：每一步的输入 / 输出 / 约束</b></summary>

| 阶段 | 输入 | 输出 | 关键约束 |
|---|---|---|---|
| **① 获取提示词和剧本** | 剧本 DOCX/PDF、分镜、人物/场景参考图、自然语言需求 | 结构化 `project.json`、素材清单、连续性表 | 保留原始素材；不覆盖；素材/生成媒体进 `data/`（gitignored） |
| **② 运行 Skill** | 剧本、人物、场景、时长/画幅/风格 | 镜头表、桥段表、文字 cue、SFX 表、对白事件 | 已内化，无需外挂 Skill 目录；第一人称 POV、镜头完整、连续性 |
| **③ 构建 MiniMax 提示词** | 镜头表、参考图、角色/场景描述 | 每镜 `prompt.txt` + 校验报告 | H3 官方三字段/Ref2VA；禁字/水印/叠加图形；`non_diegetic_music: N/A` |
| **④ 生成** | 提示词、关键帧、参考图 | `clips/`、`bridges/`、`keyframes/`、manifest | 按镜头硬切点分段；真实首尾帧桥段；云端自动关机；可续跑 |
| **⑤ 制作特效与声音** | 片段、剧本、音效素材、字体 | `bgm.wav`、`sfx.wav`、`dialogue.wav`、`overlay_ink_v3_hero.mov`、成片 | 三轨分离；统一角色声线；字幕全覆盖；-14 LUFS / ≤ -1 dBTP |
| **⑥ QC 与交付** | 成片、manifest、质检规则 | `qc_report.json`、预览联系表、最终 MP4 | 自动 PASS 与人工 pending 分开；不伪造通过 |

</details>

---

## 🧭 提示词与迭代优化路径

<img src="docs/assets/optimization-path.svg" alt="Prompt and Iteration Path V1 to V5" width="100%"/>

从 V1 到 V5，用户每一次提示词反馈都被转化为**可复用的工程规则**，并已内化到 [`CLAUDE.md`](CLAUDE.md) 的系统提示词中：

| 版本 | 用户驱动的关键变化 | 沉淀规则 |
|---|---|---|
| **V1** | 剧本 + 人物图 → 4K 长视频；按镜头硬切点分段 | 先云端跑通，再分段生成；不拆单一镜头 |
| **V2** | 恐怖片宣传片架构 v2；真实首尾帧桥段；三轨分离；Ink V3 Hero | 镜头表 + 桥段端点哈希；H3 禁字/禁乐；一条连续 BGM |
| **V3** | 第一人称 POV；不展示男主脸；S1 独白音色统一 | POV 规则保留；同角色一次声音表演；参考图绑定 |
| **V4** | 16:9 冷色调；8 张场景参考；女主黑装；2/3 快节奏 + 提示词重写；手机全程熄屏；满血 BF16 原生 20 步 | 冷色/场景/人物连续性；手机熄屏约束；节奏与交接重写；统一配音 + 小提琴 BGM |
| **V5** | HappyWan official 720P；豆包 3.0 情绪配音；Freesound 真实素材；EDL 逐项修复；参考旁白与双语字幕；参考片尾与 BGM 戛然而止；音量校准 | 情绪配音与字幕全覆盖；真实素材；EDL 帧精确修复；一致性优先；旁白电平按最终混音校准；QC 诚实 |

> 完整记录（含用户原始提示词、每轮修复清单、技术实现、踩坑与最终参数）见 **[`docs/optimization-history-v1-v5.md`](docs/optimization-history-v1-v5.md)**。
>
> 内化后的系统提示词见 **[`CLAUDE.md`](CLAUDE.md)**；通用 Agent 操作手册见 **[`docs/agent-playbook.md`](docs/agent-playbook.md)**。

---

## ⚡ 快速开始

### 1. 环境要求

- Windows 10/11（当前流水线脚本以 Windows 路径为主；Linux/macOS 可按脚本调整路径）
- Python 3.12（项目内 `.venv`）
- Node.js 18+（H3 云端插件运行时）
- FFmpeg / ffprobe（放入 `tools/ffmpeg/bin/`，或加入 PATH）
- 可选：NVIDIA GPU（本地透明层渲染 `moderngl`；无 GPU 可改用其他环境）

```powershell
# 1) 安装 Python 依赖
python -m venv .venv
.venv\Scripts\pip install -r requirements-film-v2.txt

# 2) 准备 ffmpeg：把 ffmpeg.exe / ffprobe.exe 放到 tools\ffmpeg\bin\
#    （该目录已 gitignore，不随仓库提交）

# 3) 复制配置模板并填写本地密钥（见下一节）

# 4) 自检（只检查文件/程序存在，不打印密钥）
.venv\Scripts\python.exe scripts\doctor.py
```

### 2. 配置 API Key

真实密钥**只写入 gitignored 本地配置**；仓库只提交 `*.example.json` 模板。详见 **[`config/README.md`](config/README.md)**。

```powershell
Copy-Item config\compshare\config.example.json config\compshare\config.json
Copy-Item config\hualong\config.example.json config\hualong\config.json
Copy-Item config\volcengine\config.example.json config\volcengine\config.json
Copy-Item config\minimax-h3-cloud\config.example.json config\minimax-h3-cloud\config.json
# 然后编辑上述本地文件，填入你自己的 Key；不要提交到 Git
```

### 3. 用自然语言让 Agent 生成视频

在仓库根目录打开 Claude Code（或其他代码 Agent），直接用自然语言描述需求：

```text
请按本仓库 V5 流程制作一条视频：
剧本是 v5素材/最终版-白手套_剧本与24镜分镜表(2).docx，参考图在 v5素材/。
输出 1280×720、16:9、24fps。
先做 Skill 分析并输出镜头表，再用 h3_prompt.py 生成/校验 H3 官方提示词；
用 HappyWan official 或 MiniMax H3 生成 24 镜 + 23 桥；
后期完成豆包 3.0 统一配音、Freesound CC0 配乐与 SFX、Ink V3 Hero 字幕/片名、合成与 QC。
密钥只从本地 gitignored 配置读取，不要打印；任务结束确认云实例已停止。
成片输出到 data/film-projects/<新项目名>/output/，并如实报告 QC 状态。
```

Agent 会按 [`docs/agent-playbook.md`](docs/agent-playbook.md) 分阶段执行；你只需要提供剧本、素材和自然语言要求。

---

## 🗣️ 用自然语言驱动 Agent

### 推荐自然语言模板

| 场景 | 示例提示词 |
|---|---|
| **新项目** | 「读取 `xxx.docx` 剧本和 `refs/` 参考图，按本仓库架构做一条 16:9 冷色调短片；先出镜头表与 H3 提示词，再生成、配音、配乐、加字幕、QC，最后交付成片和清单。」 |
| **只生成提示词** | 「用 `h3_prompt.py` 把 `draft.txt` 重写成 FL2VA 官方三字段提示词，时长 8 秒，16:9，并运行 check 校验。」 |
| **续跑/补段** | 「只补生成 `G12` 和 `b12`，使用 `--resume`；其余片段复用已有 manifest；完成后更新拼接与 QC。」 |
| **后期修复** | 「按以下时间码修复成片：删除 14–21s、裁剪 78–83s、在 118s 做 8 帧 zoomin 转场；保持音频同步，重新合成并 QC。」 |
| **声音重制** | 「用豆包 3.0 重配所有对白，固定林默低沉悬疑男声、妻子知性女声；全部语音配字幕，混音 -14 LUFS。」 |
| **只做台词录音** | 「从 Word 提取全部人物台词，用豆包 3.0 生成录音，文件名用说话文字，打包成 zip。」 |

### Agent 执行原则（内化于 `CLAUDE.md`）

1. **先读剧本/Skill，再写提示词，再生成**；不跳过结构化。
2. **画面 / 声音 / 文字三轨分离**；视频模型不出字、不出配乐。
3. **一致性优先**：POV、人物、服装、场景、道具、手机状态、字幕与画面剧情必须一致；不一致宁可不加。
4. **所有付费任务可追溯、可续跑、自动关机**；不重复提交已有成功产物。
5. **密钥不落盘到仓库/日志/对话**；不打印任何 Key。
6. **QC 诚实**：自动 PASS 与人工 `pending` 分开写；未人工复核不写成通过。

---

## 🔑 配置与 API Key 填写位置

> 仓库内**没有任何真实 API Key**；所有密钥文件已加入 `.gitignore`。完整说明见 **[`config/README.md`](config/README.md)**。

| 密钥 / 配置 | 本地文件（gitignored） | 填写字段 |
|---|---|---|
| 优云智算 CompShare | `config/compshare/config.json` | `profiles.minimax-h3.public_key` / `private_key` |
| 火龙 API（关键帧 / HappyWan official） | `config/hualong/config.json` | `apiKey` |
| 火山方舟 / 豆包语音 3.0 | `config/volcengine/config.json` | `apiKey` / `accessKeyId` / `secretAccessKey` / `speechApiKey` |
| MiniMax H3 云实例 | `config/minimax-h3-cloud/config.json` | `provider.resourceId` 等（不含 Key） |
| DeepSeek（提示词重写器） | 环境变量 `DEEPSEEK_API_KEY` | 由 `api_profiles.json` 引用，不落盘 |
| 通义（可选/旧实验） | `config/tongyi/config.json` | `accessKeyId` / `accessKeySecret` |

**安全底线**：`config/*/config.json`、`local-backup/`、`data/`、`state/`、`logs/`、`outputs/`、`tmp/`、`v3/v4/v5素材/`、`恐怖片素材/`、`*.zip` 均不提交；`*.example.json` 只包含占位符。

---

## 🧰 脚本与流水线

| 模块 | 脚本 | 用途 |
|---|---|---|
| 环境自检 | `scripts/doctor.py` | 检查 Node / FFmpeg / 依赖 / 配置模板（不打印密钥） |
| 云端 H3 | `scripts/h3.ps1`、`scripts/h3.sh`、`scripts/film_pipeline.py` | 优云实例状态、关键帧/视频/拼接 |
| 提示词重写 | `scripts/h3_prompt.py`、`scripts/h3-prompt.ps1/.sh` | build / rewrite / check / guides / profiles |
| 核心调度 | `scripts/film_v2_core.py` | validate / keyframes / shots / boundaries / bridges / assemble-picture / qc |
| 规划 | `scripts/plan_white_gloves_v5.py`、`plan_white_gloves_v2/v3/v4.py` | 项目 schema、镜头/桥段/字幕/SFX/对白事件 |
| 关键帧/资产 | `scripts/hualong_image.py`、`scripts/film_v4_assets.py` | 火龙 GPT-Image-2.6 4K 图像 |
| 视频生成 | `scripts/film_v5_happywan.py`、`scripts/run_v5_batch.py` | HappyWan official 720P 批量生成 |
| 剪辑修复 | `scripts/film_v5_fixed_edit.py` | EDL 剪除 / 裁剪 / xfade / 慢放 / 黑场 |
| 配音 | `scripts/film_v5_fixed_dialogue.py`、`scripts/film_v5_word_dialogue_audio.py` | 豆包 3.0 情绪配音 / 全人物台词录音 |
| 配乐与音效 | `scripts/film_v5_fixed_audio.py`、`film_v5_horror_audio.py`、`film_v4_audio.py` | Freesound CC0 配乐/SFX/ambient、混音 loudnorm |
| 透明字效 | `scripts/film_v2_ink.py` + `film_v2_ink.frag` | Ink V3 Hero ProRes 4444 Alpha |
| 合成 | `scripts/film_v2_overlay.py` | 基础画面 + 透明层 + 混音（不含画布版） |
| 质检 | `scripts/film_v5_qc.py`、`film_v5_refcut_qc.py`、`film_v2_qc.py` | 结构/媒体/响度/字幕/重叠检查 |
| 参考旁白融合 | `scripts/film_v5_refcut_build.py` | 参考旁白 + 双语字幕 + 片尾替换 + BGM 切换 |

```powershell
# 常用命令（示例）
.venv\Scripts\python.exe scripts\doctor.py
.venv\Scripts\python.exe scripts\h3_prompt.py profiles
.venv\Scripts\python.exe scripts\film_v2_core.py --project <id> validate
.venv\Scripts\python.exe scripts\film_v5_refcut_qc.py
```

---

## 📦 最终交付（V5）

**最终版本**：`white-gloves-v5-refcut`（《白手套》V5 参考旁白融合版）

| 项目 | 值 |
|---|---|
| 成片 | `data/film-projects/white-gloves-v5-refcut/output/white-gloves-v5-refcut.mp4` |
| 规格 | 1280×720 / 24fps / **3236 帧 / 134.833333s** / 40,603,651 bytes |
| sha256 | `8e1b630c36a0fc8673113c634f2ad60940d2abc0b3579703f2c2344113a6c08e` |
| 音频 | AAC 48kHz 立体声；约 **-14.52 LUFS / -1.35 dBTP** |
| 参考视频 | `data/film-projects/white-gloves-v5-refcut/input/reference.mp4`（归档） |
| 全人物台词录音 | `data/film-projects/white-gloves-v5-refcut/output/白手套_V5_全人物台词录音.zip`（18 个 WAV） |
| 质检 | 自动 QC **PASS**；总体 **INCOMPLETE**（人工听审/一致性/字体/片尾听感 5 项 pending） |
| 预览 | `output/v5_refcut_preview.jpg`、`output/preview_frames/` |
| 详细说明 | [`docs/final-v5-delivery.md`](docs/final-v5-delivery.md) |

> 旧版 V1–V4 数据已按用户要求删除；V5 原版与 fixed 中间版保留在 `data/film-projects/` 作为对照（gitignored）。最终以 `white-gloves-v5-refcut` 为准。

---

## 🧪 质检与交付诚实性

- **自动检查**：帧数、分辨率、fps、音频流、响度/真峰值、字幕字体、音频/字幕重叠、manifest 当前性、beatgrid 等。
- **人工复核（保持 `pending`）**：听审、配音情绪一致性、字幕与画面剧情一致性、字体一致性、片尾转场/BGM 听感、场景遵循、声纹、OCR/伪字、桥段端点语义等。
- **报告规则**：`automated_status: PASS` 只代表自动检查通过；`status: INCOMPLETE` 表示人工项未完成，**不得**描述为“人工 QC 已通过”。
- 报告样例：`data/film-projects/white-gloves-v5-refcut/output/qc_report.json`。

---

## 📁 仓库结构

```text
minimax-h3/
├── README.md                       # 本文件（高 Star 风格总览）
├── CLAUDE.md                       # 系统提示词：Agent 每一步必须遵循的规则与优化路径
├── AGENTS.md                       # 通用 Agent 入口（Claude Code / 其他代码 Agent）
├── requirements-film-v2.txt        # Python 依赖
├── .gitignore
├── assets/fonts/                   # Ink V3 Hero 字体与许可
├── config/
│   ├── README.md                   # API Key 填写位置说明（不含密钥）
│   ├── .env.example
│   ├── compshare/config.example.json
│   ├── hualong/config.example.json
│   ├── volcengine/config.example.json
│   ├── tongyi/config.example.json
│   ├── minimax-h3-cloud/config.example.json
│   └── comfyui-user/minimax_h3_rewriter/api_profiles.json
├── docs/
│   ├── assets/                     # 架构图 SVG（hero / architecture / optimization-path）
│   ├── agent-playbook.md           # 自然语言一条龙操作手册
│   ├── optimization-history-v1-v5.md  # V1→V5 完整迭代记录（含用户提示词）
│   ├── skills-internalized.md      # 内化的影视 Skill 与导演规则
│   ├── final-v5-delivery.md        # 最终 V5 交付说明
│   ├── film-v5-word-dialogue-audio.md
│   ├── prompt-rewriter.md          # 提示词重写器说明
│   └── patches.md                  # 上游插件补丁记录
├── scripts/                        # 视频 Agent 流水线脚本（无网页/画布）
├── tests/                          # 自动化测试
├── tools/
│   ├── README.md                   # ffmpeg 本地安装说明
│   └── ffmpeg/bin/                 # 本地 ffmpeg（gitignored）
├── vendor/
│   ├── MiniMax-H3-Cloud/           # 云端生成插件（只读上游）
│   └── MiniMax-H3-Prompt-Rewriter/ # H3 提示词重写器（MIT，只读上游）
├── data/                           # 本地素材、项目、成片（gitignored）
├── local-backup/                   # 大智安装包/授权书/文娱岛 Skills 本地备份（gitignored）
└── tmp/ logs/ state/ outputs/      # 运行时目录（gitignored）
```

---

## 🔐 安全与隐私

- **不提交密钥**：仓库全量审计确认无真实 API Key；只提交 `*.example.json` 模板与 `api_profiles.json`（仅环境变量名）。
- **不提交生成媒体**：`data/`、`state/`、`logs/`、`outputs/`、`tmp/` 均 gitignored。
- **不提交授权/安装包**：大智创作平台安装包、著作权授权书、文娱岛 AI 影视 Skills 备份、`vendor/DazhiApp` 均移入 `local-backup/` 并 gitignore。
- **云端费用纪律**：付费前查库存/价格/余额；默认任务结束自动关机；禁止无故 `--keep-running`；已有成功产物不重复提交。
- **私有仓库**：GitHub 仓库保持 Private。

---

## 📚 文档与致谢

- [自然语言一条龙工作手册](docs/agent-playbook.md)
- [V1 → V5 完整迭代优化记录](docs/optimization-history-v1-v5.md)
- [内化的影视 Skill 与导演规则](docs/skills-internalized.md)
- [最终 V5 交付说明](docs/final-v5-delivery.md)
- [配置与 API Key 填写位置](config/README.md)
- [提示词重写器说明](docs/prompt-rewriter.md)
- [上游插件补丁](docs/patches.md)

**致谢与许可**：
- [pytraveler/MiniMax-H3-Prompt-Rewriter-ComfyUI](https://github.com/pytraveler/MiniMax-H3-Prompt-Rewriter-ComfyUI)（MIT）
- MiniMax H3 Cloud 插件（上游仓库，只读随附）
- [vibe-motion/sound](https://github.com/vibe-motion/sound) 与 Freesound CC0 素材作者
- Ink V3 Hero 字体：Ma Shan Zheng、Zhi Mang Xing（OFL，见 `assets/fonts/`）
- 文娱岛 AI 影视 Skills（已内化；原始备份在 `local-backup/`，不随仓库分发）

<div align="center">

**⭐ 如果这个架构对你有帮助，欢迎 Star 支持持续迭代**

<sub>v2.0 · Video Agent Only · Built for Claude Code & General Agents</sub>

</div>
