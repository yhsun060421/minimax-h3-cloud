<div align="center">

<img src="docs/assets/hero.svg" alt="MiniMax H3 Video Agent" width="100%"/>

# MiniMax H3 Video Agent · 通用影视生产架构

**从剧本到成片的一条龙 AI 影视生产 Agent 架构（通用、可复用、作品与架构分离）**

[![Version](https://img.shields.io/badge/version-2.3-22D3EE?style=for-the-badge&labelColor=0B1324)](https://github.com/yhsun060421/minimax-h3-cloud/releases/tag/v2.3)
[![Architecture](https://img.shields.io/badge/Architecture-General-818CF8?style=for-the-badge&labelColor=0B1324)](#-整体架构)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white&labelColor=0B1324)](requirements-film-v2.txt)
[![Node](https://img.shields.io/badge/Node.js-18%2B-339933?style=for-the-badge&logo=node.js&logoColor=white&labelColor=0B1324)](#-快速开始)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-required-007808?style=for-the-badge&logo=ffmpeg&logoColor=white&labelColor=0B1324)](#-快速开始)
[![Repo](https://img.shields.io/badge/GitHub-Public-22C55E?style=for-the-badge&logo=github&labelColor=0B1324)](https://github.com/yhsun060421/minimax-h3-cloud)
[![License](https://img.shields.io/badge/License-MIT-F59E0B?style=for-the-badge&labelColor=0B1324)](LICENSE)

**自然语言驱动** · **Skill 内化** · **H3 官方提示词** · **云端生成** · **三轨后期** · **实测 QC**

</div>

---

## 📑 目录

- [✨ 项目简介](#-项目简介)
- [🏗️ 整体架构](#-整体架构)
- [🧭 提示词与架构迭代路径](#-提示词与架构迭代路径)
- [⚡ 快速开始](#-快速开始)
- [🗣️ 用自然语言驱动 Agent](#️-用自然语言驱动-agent)
- [🔑 配置与 API Key 填写位置](#-配置与-api-key-填写位置)
- [🧰 通用脚本与流水线](#-通用脚本与流水线)
- [📦 作品目录约定](#-作品目录约定)
- [🧪 质检与交付诚实性](#-质检与交付诚实性)
- [📁 仓库结构](#-仓库结构)
- [🔐 安全与隐私](#-安全与隐私)
- [📚 文档与致谢](#-文档与致谢)

---

## ✨ 项目简介

**MiniMax H3 Video Agent** 是一个通用的 AI 影视生产架构：输入任意剧本、分镜或自然语言需求，Agent 按内化的影视 Skill 完成

> **获取提示词和剧本 → 运行 Skill → 构建 MiniMax 提示词 → 生成 → 制作特效/声音/字幕 → 质检 → 交付成片**

**架构与作品分离**：
- 本仓库根目录是**通用架构**：只包含通用流水线、提示词重写器、云端生成插件、后期/质检工具与通用文档；
- 具体影片放在本地独立子文件夹 **`作品N/`**（如 `作品1/`，已 gitignore），不属于架构本体；
- 架构文档、系统提示词与脚本**不绑定任何具体作品**；所有作品共用同一套规则，作品专属的提示词/素材/脚本/迭代记录留在各自作品文件夹中。

### 核心能力

| 能力 | 说明 |
|---|---|
| 🎬 **剧本结构化** | 剧本/分镜 → 镜头表（时间区间、景别、主运镜、焦段、轴线、焦点、出点转场） |
| 🧠 **Skill 内化** | 路由、剧本→分镜提示词、H3 提示词写作、导演/摄影规则、关键帧提示词引擎、真实音效工作流 |
| 🧾 **H3 官方提示词** | 三字段 / Ref2VA 六段格式；禁字、禁水印、禁非叙事音乐；自动校验 |
| ☁️ **双视频后端** | MiniMax H3（优云智算，自动开关机）+ HappyWan official（火龙 API，720P 16:9） |
| 🌉 **真实首尾帧桥段** | 相邻叙事段之间用真实尾帧→首帧 FL2VA 桥段，端点 SHA256 溯源 |
| 🎙️ **统一配音** | 豆包语音合成 3.0，固定角色声线，情绪 Inline Tag + instructions，全部语音配字幕 |
| 🎵 **sound skill + 原创配乐与 SFX** | 内嵌 sound skill：**做音效先检索 Freesound CC0 真实素材**；连续 BGM + 独立 SFX + 环境底噪，48kHz / -14 LUFS |
| ✒️ **Ink V3 Hero 透明字效** | GPU 着色器逐字动效、重点词异字体/异色/放大、墨迹侵蚀、片边雾/灰烬，ProRes 4444 Alpha |
| 🎞️ **帧精确剪辑** | EDL 剪除/裁剪/xfade/acrossfade/慢放/黑场；双语字幕；片尾与 BGM 控制 |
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
| **① 获取提示词和剧本** | 剧本 DOCX/PDF、分镜、人物/场景参考图、自然语言需求 | 结构化 `project.json`、素材清单、连续性表 | 保留原始素材；不覆盖；素材/生成媒体进作品目录（gitignored） |
| **② 运行 Skill** | 剧本、人物、场景、时长/画幅/风格 | 镜头表、桥段表、文字 cue、SFX 表、对白事件 | 已内化，无需外挂 Skill 目录；镜头完整、连续性 |
| **③ 构建 MiniMax 提示词** | 镜头表、参考图、角色/场景描述 | 每镜 `prompt.txt` + 校验报告 | H3 官方三字段/Ref2VA；禁字/水印/叠加图形；`non_diegetic_music: N/A` |
| **④ 生成** | 提示词、关键帧、参考图 | `clips/`、`bridges/`、`keyframes/`、manifest | 按镜头硬切点分段；真实首尾帧桥段；云端自动关机；可续跑 |
| **⑤ 制作特效与声音** | 片段、剧本、音效素材、字体 | `bgm.wav`、`sfx.wav`、`dialogue.wav`、透明字效层、成片 | 三轨分离；统一角色声线；字幕全覆盖；-14 LUFS / ≤ -1 dBTP |
| **⑥ QC 与交付** | 成片、manifest、质检规则 | `qc_report.json`、预览联系表、最终 MP4 | 自动 PASS 与人工 pending 分开；不伪造通过 |

</details>

---

## 🧭 提示词与架构迭代路径

<img src="docs/assets/optimization-path.svg" alt="Prompt and Architecture Iteration Path" width="100%"/>

架构在多个作品迭代中逐步沉淀出**通用规则**；这些规则不依赖任何具体作品，已内化到 [`CLAUDE.md`](CLAUDE.md) 的系统提示词：

| 迭代阶段 | 通用能力变化 | 沉淀规则 |
|---|---|---|
| **V1** | 云端 H3 跑通；剧本/参考图 → 关键帧 → 分段生成 → 拼接 | 按镜头硬切点分段；不硬拆单一连续镜头 |
| **V2** | 镜头表 + 真实首尾帧桥段 + 三轨（画面/音频/透明字效） | 桥段端点哈希；H3 禁字/禁乐；一条连续 BGM；Ink 透明层 |
| **V3** | 第一人称/主观视角；参考图绑定；单角色一次声音表演 | POV 规则；参考图只锁特征；声线一致 |
| **V4** | 画幅/色调/场景参考/服装连续性；节奏压缩 + 提示词重写；禁用元素约束 | 用户约束写入提示词；动作节拍与交接重写；统一配音 + 原创 BGM |
| **V5** | 情绪 TTS、字幕全覆盖、真实素材、EDL 帧精确修复、一致性筛选、音量校准、片尾/BGM 控制 | 旁白按最终混音电平校准；不一致字幕宁可不加；QC 诚实 |

> 通用操作手册见 **[`docs/agent-playbook.md`](docs/agent-playbook.md)**；内化 Skill 见 **[`docs/skills-internalized.md`](docs/skills-internalized.md)**。
>
> 具体作品的提示词与完整迭代记录放在作品目录（例如本地 `作品1/文档/`），**不写入通用架构文档**。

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
请按本仓库通用架构制作一条视频：
剧本是 <path/to/script.docx>，参考图在 <path/to/refs/>。
输出 <画幅>、<帧率>、<时长>。
先做 Skill 分析并输出镜头表，再用 h3_prompt.py 生成/校验 H3 官方提示词；
用 HappyWan official 或 MiniMax H3 生成镜头与真实首尾帧桥段；
后期完成统一配音、配乐、SFX、Ink V3 Hero 字幕/片名、合成与 QC。
密钥只从本地 gitignored 配置读取，不要打印；任务结束确认云实例已停止。
成片输出到作品目录（如 作品1/项目数据/<work-id>/output/），并如实报告 QC 状态。
```

Agent 会按 [`docs/agent-playbook.md`](docs/agent-playbook.md) 分阶段执行；你只需要提供剧本、素材和自然语言要求。

---

## 🗣️ 用自然语言驱动 Agent

### 推荐自然语言模板

| 场景 | 示例提示词 |
|---|---|
| **新作品** | 「读取 `<script.docx>` 和 `<refs/>` 参考图，按本仓库架构做一条 `<画幅/色调/时长>` 短片；先出镜头表与 H3 提示词，再生成、配音、配乐、加字幕、QC，最后交付成片和清单。」 |
| **只生成提示词** | 「用 `h3_prompt.py` 把 `draft.txt` 重写成 FL2VA 官方三字段提示词，时长 8 秒，16:9，并运行 check 校验。」 |
| **续跑/补段** | 「只补生成 `<shot-id>` 和 `<bridge-id>`，使用 `--resume`；其余片段复用已有 manifest；完成后更新拼接与 QC。」 |
| **后期修复** | 「按以下时间码修复成片：删除 `14–21s`、裁剪 `78–83s`、在 `118s` 做 8 帧 zoomin 转场；保持音频同步，重新合成并 QC。」 |
| **声音重制** | 「用豆包 3.0 重配所有对白，固定角色声线；全部语音配字幕，混音 -14 LUFS。」 |
| **只做台词录音** | 「从 Word 提取全部人物台词，用豆包 3.0 生成录音，文件名用说话文字，打包成 zip。」 |

### Agent 执行原则（内化于 `CLAUDE.md`）

1. **先读剧本/Skill，再写提示词，再生成**；不跳过结构化。
2. **画面 / 声音 / 文字三轨分离**；视频模型不出字、不出配乐。
3. **一致性优先**：POV、人物、服装、场景、道具、用户禁用项、字幕与画面剧情必须一致；不一致宁可不加。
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

**安全底线**：`config/*/config.json`、`作品*/`、`local-backup/`、`data/`、`state/`、`logs/`、`outputs/`、`tmp/`、`*.zip` 均不提交；`*.example.json` 只包含占位符。

---

## 🧰 通用脚本与流水线

| 模块 | 脚本 | 用途 |
|---|---|---|
| 环境自检 | `scripts/doctor.py` | 检查 Node / FFmpeg / 依赖 / 配置模板（不打印密钥） |
| 云端 H3 | `scripts/h3.ps1`、`scripts/h3.sh`、`scripts/film_pipeline.py` | 优云实例状态、关键帧/视频/拼接 |
| 提示词重写 | `scripts/h3_prompt.py`、`scripts/h3-prompt.ps1/.sh` | build / rewrite / check / guides / profiles |
| 核心调度 | `scripts/film_v2_core.py` | validate / keyframes / shots / boundaries / bridges / assemble-picture / qc |
| 关键帧/资产 | `scripts/hualong_image.py` | 火龙 GPT-Image-2.6 4K 图像 |
| 配乐与音效 | `scripts/film_v2_audio.py`、`scripts/sound_skill.py`、`.claude/skills/sound/` | **先用 sound skill 检索/下载 Freesound CC0 素材**；原创 BGM / SFX / 环境底噪、混音 loudnorm |
| 透明字效 | `scripts/film_v2_ink.py` + `film_v2_ink.frag` | Ink V3 Hero ProRes 4444 Alpha |
| 合成 | `scripts/film_v2_overlay.py` | 基础画面 + 透明层 + 混音（不含画布版） |
| 质检 | `scripts/film_v2_qc.py` | 结构/媒体/响度/字幕检查 |

> 具体作品的生产脚本、素材与成片属于作品档案，放在本地作品目录中，不进入通用架构 `scripts/`。

```powershell
# 常用命令（示例）
.venv\Scripts\python.exe scripts\doctor.py
.venv\Scripts\python.exe scripts\h3_prompt.py profiles
.venv\Scripts\python.exe scripts\film_v2_core.py --project <work-id> validate
```

---

## 🔊 sound skill（音效优先工作流）

仓库已内嵌 **sound skill**：`.claude/skills/sound/`（Freesound 搜索/下载），统一入口 `scripts/sound_skill.py`。

**规则：任何项目在制作音效/BGM 素材时，必须先用 sound skill 搜索并优先下载 CC0 真实素材，再进入混音；禁止跳过 skill 直接程序化合成音效（除非 sound skill 无合适素材或用户明确要求）。**

```powershell
# 搜索 CC0 真实音效（显示下载量/评分/许可/试听链接）
.venv\Scripts\python.exe scripts\sound_skill.py freesound "soft whoosh" --license cc0 --urls -n 5

# 按 fs:ID 下载到作品音频目录
.venv\Scripts\python.exe scripts\sound_skill.py get 作品1/项目数据/<work-id>/audio/freesound fs:<id1> fs:<id2>
reesound fs:<id1> fs:<id2>
```

- 缓存固定在项目内 `data/sound-skill/cache/`（gitignored）。
- 每条素材记录来源、作者、许可到 `audio/freesound/attribution.json`；非 CC0 素材需按许可署名。
- 详细用法见 [`docs/agent-playbook.md`](docs/agent-playbook.md) 与 `docs/skills-internalized.md`。

## 📦 作品目录约定

架构与作品分离：整个项目根目录是架构，具体作品放在根目录下的 `作品N/` 子文件夹（本地，gitignored）：

```text
作品1/                          # 第一个作品（本地，不提交架构仓库）
├── README.md                   # 作品说明（使用哪个版本架构、交付物）
├── 素材/                       # 原始剧本、参考图、分镜
├── 项目数据/                   # project.json、clips、audio、output 成片与 QC
├── 文档/                       # 该作品的迭代记录与专属说明
└── 脚本/                       # 该作品专属生产脚本（作为作品档案）
```

- 通用架构不包含任何作品专属提示词、素材、成片或脚本。
- 新作品新建 `作品2/`、`作品3/`…，复用根目录架构即可。

> 当前本地第一个作品见 `作品1/README.md`（不在 GitHub 仓库中）。

---

## 🧪 质检与交付诚实性

- **自动检查**：帧数、分辨率、fps、音频流、响度/真峰值、字幕字体、音频/字幕重叠、manifest 当前性、beatgrid 等。
- **人工复核（保持 `pending`）**：听审、配音情绪一致性、字幕与画面剧情一致性、字体一致性、片尾转场/BGM 听感、场景遵循、声纹、OCR/伪字、桥段端点语义等。
- **报告规则**：`automated_status: PASS` 只代表自动检查通过；`status: INCOMPLETE` 表示人工项未完成，**不得**描述为“人工 QC 已通过”。

---

## 📁 仓库结构

```text
minimax-h3/
├── README.md                       # 本文件（通用架构总览）
├── CLAUDE.md                       # 系统提示词：通用规则与内化优化路径
├── AGENTS.md                       # 通用 Agent 入口（Claude Code / 其他代码 Agent）
├── LICENSE                         # MIT License
├── requirements-film-v2.txt        # Python 依赖
├── .gitignore
├── .claude/skills/sound/           # 内嵌 sound skill（Freesound 音效搜索/下载）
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
│   ├── assets/                     # 通用架构图 SVG（hero / architecture / optimization-path）
│   ├── agent-playbook.md           # 通用自然语言一条龙操作手册
│   ├── skills-internalized.md      # 内化的影视 Skill 与导演规则（通用）
│   ├── prompt-rewriter.md          # 提示词重写器说明
│   └── patches.md                  # 上游插件补丁记录
├── scripts/                        # 通用视频 Agent 流水线脚本（无网页/画布）
├── tests/                          # 自动化测试
├── tools/
│   ├── README.md                   # ffmpeg 本地安装说明
│   └── ffmpeg/bin/                 # 本地 ffmpeg（gitignored）
├── vendor/
│   ├── MiniMax-H3-Cloud/           # 云端生成插件（只读上游）
│   └── MiniMax-H3-Prompt-Rewriter/ # H3 提示词重写器（MIT，只读上游）
├── 作品1/                          # 第一个作品（本地，gitignored；不含脚本）
├── local-backup/                   # 本地软件/授权/技能备份（gitignored）
├── data/ state/ logs/ outputs/ tmp/ # 运行时目录（gitignored）
```

---

## 🔐 安全与隐私

- **不提交密钥**：仓库全量审计确认无真实 API Key；只提交 `*.example.json` 模板与 `api_profiles.json`（仅环境变量名）。
- **不提交作品与生成媒体**：`作品*/`、`data/`、`state/`、`logs/`、`outputs/`、`tmp/` 均 gitignored。
- **不提交授权/安装包**：软件安装包、授权书、技能备份、`vendor/DazhiApp` 均移入 `local-backup/` 并 gitignore。
- **云端费用纪律**：付费前查库存/价格/余额；默认任务结束自动关机；禁止无故 `--keep-running`；已有成功产物不重复提交。
- **开源许可**：本项目采用 MIT License；GitHub 仓库公开（Public）。

---

## 📚 文档与致谢

- [通用 Agent 工作手册](docs/agent-playbook.md)
- [内化的影视 Skill 与导演规则](docs/skills-internalized.md)
- [配置与 API Key 填写位置](config/README.md)
- [提示词重写器说明](docs/prompt-rewriter.md)
- [上游插件补丁](docs/patches.md)

**致谢与许可**：
- [pytraveler/MiniMax-H3-Prompt-Rewriter-ComfyUI](https://github.com/pytraveler/MiniMax-H3-Prompt-Rewriter-ComfyUI)（MIT）
- MiniMax H3 Cloud 插件（上游仓库，只读随附）
- [vibe-motion/sound](https://github.com/vibe-motion/sound) 与 Freesound CC0 素材作者
- Ink V3 Hero 字体：Ma Shan Zheng、Zhi Mang Xing（OFL，见 `assets/fonts/`）
- [vibe-motion/sound](https://github.com/vibe-motion/sound)（已内嵌于 `.claude/skills/sound/`，经 `scripts/sound_skill.py` 调用）
- 文娱岛 AI 影视 Skills（已内化；原始备份在 `local-backup/`，不随仓库分发）

<div align="center">

**⭐ 如果这个架构对你有帮助，欢迎 Star 支持持续迭代**

<sub>v2.3 · General Video Agent Architecture · MIT License · Built for Claude Code & General Agents</sub>

</div>
