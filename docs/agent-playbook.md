# 视频 Agent 一条龙工作流（自然语言入口）

本仓库已轻量化为**纯视频生产 Agent 仓库**：不包含网页、画布、Tailscale 或大智平台运行代码。
通用 Agent（Claude Code、Codex 以外的任意代码 Agent；本项目默认由 Claude Code 驱动）只需在仓库根目录用**自然语言**描述需求，按本手册即可完成「剧本 → 成片」全流程。

## 0. 最短自然语言示例

> 请在当前仓库中按 V5 流程制作一条视频：
> 剧本是 `v5素材/最终版-白手套_剧本与24镜分镜表(2).docx`，
> 参考图在 `v5素材/`（或指定目录）。输出 1280×720、16:9、24fps。
> 先做 Skill 分析并输出镜头表，再用提示词重写器生成 H3 官方提示词，
> 然后调用 HappyWan official / MiniMax H3 生成 24 镜 + 23 桥，
> 后期完成统一配音、配乐、SFX、Ink V3 Hero 字幕/片名、合成与 QC。
> 所有配置和密钥只从项目内 gitignored 文件读取，不要打印密钥；任务结束确认云实例已停止。
> 最终成片与质检报告输出到 `data/film-projects/<新项目名>/output/`。

Agent 接收到自然语言后，按下面 6 个阶段执行；详细约束与历史经验见 `CLAUDE.md` 与 `docs/optimization-history-v1-v5.md`。

## 1. 获取提示词和剧本

- 读取用户给的剧本/分镜（`.docx` / `.pdf` / `.md` / `.txt`）与参考图（人物、场景、道具、风格）。
- 解析出：镜头号、时间区间、景别、动作、运镜、对白、旁白、音效、道具/服装/伤痕连续性、人物关系。
- 若只有自然语言描述，先让 Agent 生成结构化 `project.json` 草稿；保留原始文件，不覆盖素材。
- 素材与生成媒体放在 `data/film-projects/<project-id>/`（gitignored）；原始素材放在项目内对应目录（gitignored）。

## 2. 运行 Skill（已内化，无需外部技能包）

仓库内化的导演/提示词/Skill 规则见 `docs/skills-internalized.md`，核心动作：

1. `ai-film-router`：判断项目类型（T2VA / I2VA / FL2VA / Ref2VA / 多镜头长片），选择工具链。
2. `h3-script-video-prompter`：剧本 → 镜头表（时间区间、景别、主运镜、焦段、轴线、焦点、出点转场）。
3. `h3-prompt-writing`：为每个镜头写 MiniMax H3 官方结构化提示词。
4. `director-laozhi` / `deepwhite-director-shooting-v3-7`：导演层面检查节奏、轴线、连续性、情绪递进。
5. `neoimage-prompt-engine`：生成关键帧/资产图提示词，绑定人物身份与场景参考。
6. sound skill（vibe-motion/sound）：从 Freesound 获取 CC0 真实音效/配乐素材（通过 `scripts/film_v5_horror_audio.py` / `film_v5_fixed_audio.py` 的工作流；外部技能包已备份，不在仓库内运行）。

产物：结构化 `project.json`（schema_version=2）与镜头/桥段/文字/音效/对白时间表。

## 3. 构建 MiniMax 提示词

```powershell
# 生成本地 Agent 用的官方指南 prompt（不调用 API）
.venv\Scripts\python.exe scripts\h3_prompt.py build --prompt-file tmp\draft.txt --task T2VA --duration 10 --aspect-ratio 16:9

# 调用 DeepSeek API 重写（需先设置 $env:DEEPSEEK_API_KEY；密钥不落盘）
.venv\Scripts\python.exe scripts\h3_prompt.py rewrite --prompt-file tmp\draft.txt --task T2VA --duration 10 --aspect-ratio 16:9 --profile deepseek

# 校验已有提示词
.venv\Scripts\python.exe scripts\h3_prompt.py check --prompt-file data\prompt-rewriter\<task>\prompt.txt --task T2VA --duration 10
```

要求：
- 三字段：`integrated_multimodal_description`、`overall_soundscape`、`non_diegetic_music`；
- 显式禁止画面文字/字幕/标志/水印/叠加图形；非叙事音乐为 `N/A`（由后期统一 BGM 负责）；
- 第一人称 POV 项目写明镜头即主角眼睛、除真实镜面外不出现主角脸；
- 参考图/服装/道具/伤痕连续性写入提示词；
- 手机镜头按用户设定写「全程熄屏全黑、不亮屏不发光」等约束；
- 长片按镜头硬切点分段；段间用真实首尾帧桥段（FL2VA），不夹断对白。

## 4. 生成（关键帧 / 视频 / 桥段）

### 4.1 准备环境

```powershell
# 1) Python 环境（项目内）
python -m venv .venv
.venv\Scripts\pip install -r requirements-film-v2.txt
# 2) ffmpeg：放入 tools\ffmpeg\bin\（ffmpeg.exe / ffprobe.exe），或把 ffmpeg 加入 PATH
# 3) 配置：按 config\README.md 复制 example → 本地 config 并填密钥（gitignored）
# 4) node：系统安装 Node.js 18+（H3 云端插件运行时）
# 5) 自检
.venv\Scripts\python.exe scripts\doctor.py
```

### 4.2 两种视频后端

- **MiniMax H3 云端（优云智算）**：`scripts/h3.ps1` / `scripts/h3.sh` / `vendor/MiniMax-H3-Cloud/.../h3-cloud.mjs`；默认任务结束自动关机，禁止无故 `--keep-running`。
- **HappyWan official（火龙 API）**：`scripts/film_v5_happywan.py`（V5 使用，720P 16:9；V5 的 24 镜 + 23 桥全部由它生成）。

```powershell
# MiniMax H3 关键帧 / 分段 / 桥段（V2 架构核心）
.venv\Scripts\python.exe scripts\film_v2_core.py --project <project-id> validate
.venv\Scripts\python.exe scripts\film_v2_core.py --project <project-id> keyframes --workers 3 --resume
.venv\Scripts\python.exe scripts\film_v2_core.py --project <project-id> shots --workers 1 --resume
.venv\Scripts\python.exe scripts\film_v2_core.py --project <project-id> bridges --workers 1 --resume
.venv\Scripts\python.exe scripts\film_v2_core.py --project <project-id> assemble-picture

# V5 HappyWan official 批量生成（参考）
.venv\Scripts\python.exe scripts\run_v5_batch.py
```

云端纪律：
- 付费前先查实时库存/价格/余额；遇到 `RetCode 226604 out of resources` 等待库存恢复，不新建替代规格（除非用户同意）；
- 每任务自动关机 + 30 分钟兜底；任务结束确认 `stopped`；
- 已成功产物用 `--resume`/manifest 复用，不重复提交付费任务；
- 用户明确要求常开实例时才可 `--keep-running`。

## 5. 制作特效、声音、字幕与合成

| 阶段 | 脚本 | 说明 |
|---|---|---|
| 关键帧/资产图 | `scripts/hualong_image.py`、`scripts/film_v4_assets.py` | 火龙 API，GPT-Image-2.6；4K 显式 `4096x2304` |
| V5 规划 | `scripts/plan_white_gloves_v5.py` | 24 镜 + 23 桥 + 字幕/音效/对白事件 |
| 剪辑/转场/裁剪 | `scripts/film_v5_fixed_edit.py` | 按 EDL 帧精确剪除/裁剪/xfade/acrossfade/慢放/黑场 |
| 配音（豆包 3.0） | `scripts/film_v5_fixed_dialogue.py`、`scripts/film_v5_word_dialogue_audio.py` | 情绪 Inline Tag + instructions；固定角色声线 |
| 配乐/SFX/ambient | `scripts/film_v5_fixed_audio.py`、`scripts/film_v5_horror_audio.py` | Freesound CC0 真实素材；避免重复节拍；3.0s 沉闷“咚” |
| 混音/响度 | `scripts/film_v4_audio.py mix` | 48kHz stereo，-14 LUFS，真峰值 ≤ -1 dBTP；旁白按原声电平校准 |
| 透明字效 | `scripts/film_v2_ink.py` + `film_v2_ink.frag` | Ink V3 Hero，ProRes 4444 Alpha，逐字动效/墨迹/片名 |
| 参考风格双语字幕 | `scripts/film_v5_refcut_build.py` | Noto Serif SC Medium + Times New Roman Italic，按参考度量校准 |
| 最终合成 | `scripts/film_v2_overlay.py compose` | 基础画面 + 透明层 + 混音；不再生成画布版 |
| 质检 | `scripts/film_v5_qc.py`、`scripts/film_v5_refcut_qc.py`、`scripts/film_v2_qc.py` | 自动结构/媒体/响度/字幕检查；人工项保持 pending |

## 6. 交付与 QC 诚实性

- 成片放 `data/film-projects/<project-id>/output/`，附 `manifest.json` / `qc_report.json` / 预览联系表。
- 自动 QC PASS ≠ 人工 QC 通过；听审、OCR/伪字、场景遵循、声纹、桥段端点语义等未人工检查时必须写 `INCOMPLETE` / `pending`。
- 不覆盖旧版成片；新版本用新目录/新文件名。
- 不在仓库内提交 `data/`、素材、生成媒体、密钥、授权书、安装包、`local-backup/`。

## 7. 目录速查

| 路径 | 内容 |
|---|---|
| `scripts/` | 视频流水线脚本（无网页/画布） |
| `docs/` | 架构、优化历史、Skill 内化、提示词重写器、补丁、V5 交付 |
| `vendor/MiniMax-H3-Cloud/` | MiniMax H3 云端插件（只读上游） |
| `vendor/MiniMax-H3-Prompt-Rewriter/` | H3 提示词重写器（只读上游） |
| `config/` | 配置模板与密钥填写说明（真实密钥 gitignored） |
| `assets/fonts/` | Ink V3 Hero 字体与许可 |
| `tools/ffmpeg/bin/` | 本地 ffmpeg/ffprobe（gitignored，按需安装） |
| `local-backup/` | 大智安装包/授权书/文娱岛 Skills 等本地备份（gitignored） |
| `data/film-projects/white-gloves-v5-refcut/` | 最终 V5 成片、预览、QC、台词录音包 |
