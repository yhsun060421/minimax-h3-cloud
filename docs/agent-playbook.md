# 通用视频 Agent 一条龙工作流（自然语言入口）

本仓库是**通用影视生产架构**：不包含网页、画布、Tailscale 或大智平台运行代码。通用 Agent（Claude Code 等）在仓库根目录用自然语言描述需求，按本手册即可完成「剧本 → 成片」全流程。

> 架构与作品分离：根目录是架构；具体作品放 `作品N/` 子文件夹（本地，gitignored），其中放素材、项目数据、专属脚本、迭代记录与成片。

## 0. 最短自然语言示例

> 请在当前仓库中按通用架构制作一条视频：
> 剧本是 `<path/to/script.docx>`，参考图在 `<path/to/refs/>`。
> 输出 `<1280×720 / 3840×2160>`、`16:9`、`24fps`。
> 先做 Skill 分析并输出镜头表，再用提示词重写器生成 H3 官方提示词，
> 然后调用 HappyWan official 或 MiniMax H3 生成镜头与真实首尾帧桥段，
> 后期完成统一配音、配乐、SFX、Ink V3 Hero 字幕/片名、合成与 QC。
> 所有配置和密钥只从项目内 gitignored 文件读取，不要打印密钥；任务结束确认云实例已停止。
> 最终成片与质检报告输出到 `作品N/项目数据/<work-id>/output/`（或 `data/film-projects/<work-id>/output/`）。

Agent 接收到自然语言后，按下面 6 个阶段执行；通用约束见 `CLAUDE.md` 与 `docs/skills-internalized.md`。

## 1. 获取提示词和剧本

- 读取用户给的剧本/分镜（`.docx` / `.pdf` / `.md` / `.txt`）与参考图（人物、场景、道具、风格）。
- 解析出：镜头号、时间区间、景别、动作、运镜、对白、旁白、音效、道具/服装/伤痕连续性、人物关系。
- 若只有自然语言描述，先让 Agent 生成结构化 `project.json` 草稿；保留原始文件，不覆盖素材。
- 素材放作品目录（如 `作品N/素材/`）；生成项目数据放 `作品N/项目数据/<work-id>/` 或 `data/film-projects/<work-id>/`（均 gitignored）。

## 2. 运行 Skill（已内化，无需外部技能包）

仓库内化的导演/提示词/Skill 规则见 `docs/skills-internalized.md`，核心动作：

1. `ai-film-router`：判断项目类型（T2VA / I2VA / FL2VA / Ref2VA / 多镜头长片），选择工具链。
2. `h3-script-video-prompter`：剧本 → 镜头表（时间区间、景别、主运镜、焦段、轴线、焦点、出点转场）。
3. `h3-prompt-writing`：为每个镜头写 MiniMax H3 官方结构化提示词。
4. 导演/摄影规则：检查节奏、轴线、连续性、情绪递进与主观视角规则。
5. `neoimage-prompt-engine`：生成关键帧/资产图提示词，绑定人物身份与场景参考。
6. **sound skill（已内嵌，`.claude/skills/sound/`）**：制作音效前必须先用 `scripts/sound_skill.py` 在 Freesound 搜索/下载 CC0 真实素材（见下方 sound skill 章节）。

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

通用要求：
- 三字段：`integrated_multimodal_description`、`overall_soundscape`、`non_diegetic_music`；
- 显式禁止画面文字/字幕/标志/水印/叠加图形；非叙事音乐为 `N/A`（由后期统一 BGM 负责）；
- 按作品要求写明视角规则（如第一人称 POV：camera 即主角眼睛、除真实镜面外不出现主角脸）；
- 参考图/服装/道具/伤痕连续性写入提示词；用户指定的禁用元素/画面状态写入对应镜头；
- 长片按镜头硬切点分段；段间用真实首尾帧桥段（FL2VA），不夹断对白。

## 4. 生成（关键帧 / 视频 / 桥段）

### 4.1 准备环境

```powershell
# 1) Python 环境（项目内）
python -m venv .venv
.venv\Scripts\pip install -r requirements-film-v2.txt
# 2) ffmpeg：放入 tools\ffmpeg\bin\（ffmpeg.exe / ffprobe.exe），或把 ffmpeg 加入 PATH
# 3) 配置：按 config\README.md 复制 example → 本地 config 并填密钥（gitignored）
# 4) node：系统安装 Node.js 18+
# 5) 自检
.venv\Scripts\python.exe scripts\doctor.py
```

### 4.2 两种视频后端

- **MiniMax H3 云端（优云智算）**：`scripts/h3.ps1` / `scripts/h3.sh` / `vendor/MiniMax-H3-Cloud/.../h3-cloud.mjs`；默认任务结束自动关机，禁止无故 `--keep-running`。
- **HappyWan official（火龙 API）**：通过 `scripts/hualong_image.py` 或作品自己的生成脚本调用（720P 16:9）。

```powershell
# MiniMax H3 通用核心流水线
.venv\Scripts\python.exe scripts\film_v2_core.py --project <work-id> validate
.venv\Scripts\python.exe scripts\film_v2_core.py --project <work-id> keyframes --workers 3 --resume
.venv\Scripts\python.exe scripts\film_v2_core.py --project <work-id> shots --workers 1 --resume
.venv\Scripts\python.exe scripts\film_v2_core.py --project <work-id> bridges --workers 1 --resume
.venv\Scripts\python.exe scripts\film_v2_core.py --project <work-id> assemble-picture
```

云端纪律：
- 付费前先查实时库存/价格/余额；遇到 `RetCode 226604 out of resources` 等待库存恢复，不新建替代规格（除非用户同意）；
- 每任务自动关机 + 30 分钟兜底；任务结束确认 `stopped`；
- 已成功产物用 `--resume`/manifest 复用，不重复提交付费任务；
- 用户明确要求常开实例时才可 `--keep-running`。

### 4.3 sound skill：制作音效前必须先执行

仓库内嵌 sound skill（`.claude/skills/sound/`），通用入口 `scripts/sound_skill.py`（默认 `--license cc0`，缓存固定在项目内 `data/sound-skill/cache/`）。

**强制流程**：任何转场/动作/环境/拟音/低频冲击等音效，先在 sound skill 中用英文关键词检索，比较下载量、评分人数、上传者描述、时长与许可，优先选 CC0；下载后记录来源到 `audio/freesound/attribution.json`，再进入混音。只有 skill 无合适素材或用户明确要求时才允许程序化合成。

```powershell
# 1) 搜索候选（显示下载量/评分/许可/试听链接）
.venv\Scripts\python.exe scripts\sound_skill.py freesound "heavy dull thud" --license cc0 --urls -n 8
.venv\Scripts\python.exe scripts\sound_skill.py freesound "rain ambience" --license cc0 -n 5
.venv\Scripts\python.exe scripts\sound_skill.py freesound "whoosh transition" --license cc0 -n 5

# 2) 将 fs:<id> 一次传入下载到作品音频目录
.venv\Scripts\python.exe scripts\sound_skill.py get 作品1/项目数据/<work-id>/audio/freesound fs:<id1> fs:<id2>
reesound fs:<id1> fs:<id2>
```

- 网络需要代理时设置 `HTTP_PROXY` / `HTTPS_PROXY`（脚本使用终端代理）。
- 用 ffmpeg 实测时长、能量位置与低频占比后再选用；不要只看下载量。
- 非 CC0（BY 等）素材按条目要求署名；BY-NC 不用于商业用途。

## 5. 制作特效、声音、字幕与合成

| 阶段 | 通用脚本（根 `scripts/`） | 说明 |
|---|---|---|
| 环境自检 | `doctor.py` | 检查 Node/FFmpeg/依赖/配置模板（不打印密钥） |
| 关键帧/资产图 | `hualong_image.py` | 火龙 API，GPT-Image-2.6；4K 显式 `4096x2304` |
| 规划/剪辑/配音 | 作品专属脚本（由 Agent 按作品需求编写/执行） | 每个作品的镜头表、EDL、TTS、混音与字幕逻辑属于作品档案 |
| 配乐/SFX | **`sound_skill.py` + `.claude/skills/sound/`**；`film_v2_audio.py` 或作品脚本混音 | **先用 sound skill 检索/下载 Freesound CC0 真实素材**，再制作连续 BGM + SFX + 环境；-14 LUFS / ≤ -1 dBTP |
| 透明字效 | `film_v2_ink.py` + `film_v2_ink.frag` | Ink V3 Hero，ProRes 4444 Alpha，逐字动效/墨迹/片名 |
| 最终合成 | `film_v2_overlay.py compose` | 基础画面 + 透明层 + 混音；不生成画布版 |
| 质检 | `film_v2_qc.py` 或作品 QC 脚本 | 自动结构/媒体/响度/字幕检查；人工项保持 pending |

通用实现建议（来自多轮迭代沉淀）：
- 配音：固定角色声线（豆包 3.0 等），情绪 Inline Tag + instructions，按镜头时间窗合成；全部语音配字幕；旁白音量按最终混音中的原声电平校准。
- 配乐/音效：避免短循环重复节拍；优先 Freesound CC0 真实素材；低频音效需低通 + 长衰减 + 适度增益并做峰值限幅。
- 剪辑修复：按 EDL 帧精确剪除/裁剪/xfade/acrossfade/慢放/黑场；每次修改重新合成、重做字幕/QC。
- 参考风格字幕：按参考视频字体度量校准（字体、字号、字距、阴影、位置）；字幕与画面剧情不一致宁可不加。

## 6. 交付与 QC 诚实性

- 成片放作品输出目录（如 `作品N/项目数据/<work-id>/output/`），附 `manifest.json` / `qc_report.json` / 预览联系表。
- 自动 QC PASS ≠ 人工 QC 通过；听审、OCR/伪字、场景遵循、声纹、桥段端点语义等未人工检查时必须写 `INCOMPLETE` / `pending`。
- 不覆盖旧版成片；新版本用新目录/新文件名。
- 不在仓库内提交 `作品*/`、`data/`、素材、生成媒体、密钥、授权书、安装包、`local-backup/`。

## 7. 目录速查

| 路径 | 内容 |
|---|---|
| `scripts/` | 通用视频流水线脚本（含 `sound_skill.py`；无网页/画布、无作品专属脚本） |
| `.claude/skills/sound/` | 内嵌 sound skill（Freesound 音效搜索/下载） |
| `docs/` | 通用架构、Skill 内化、提示词重写器、补丁 |
| `vendor/MiniMax-H3-Cloud/` | MiniMax H3 云端插件（只读上游） |
| `vendor/MiniMax-H3-Prompt-Rewriter/` | H3 提示词重写器（只读上游） |
| `config/` | 配置模板与密钥填写说明（真实密钥 gitignored） |
| `assets/fonts/` | Ink V3 Hero 字体与许可 |
| `tools/ffmpeg/bin/` | 本地 ffmpeg/ffprobe（gitignored，按需安装） |
| `作品N/` | 具体作品（素材/项目数据/文档，gitignored）；如 `作品1/` |
| `local-backup/` | 软件安装包/授权书/技能备份（gitignored） |
