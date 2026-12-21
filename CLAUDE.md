# MiniMax H3 Video Agent · 通用架构系统提示词（v2.3）

本文件对本仓库内每一步操作生效。所有 Agent（Claude Code、通用代码 Agent）必须遵循。
本仓库是**通用影视生产架构**；具体影片（作品）放在独立子文件夹 `作品N/` 中，不属于架构本体。

## 0. 语言与总原则

- 所有对话、注释、错误提示、文档使用**简体中文**。
- 本仓库是**纯视频 Agent 仓库**：只保留「剧本/提示词 → Skill 分析 → 构建 MiniMax 提示词 → 生成 → 制作特效/声音/字幕 → QC → 交付成片」一条龙通用能力。
- **架构与作品分离**：根目录架构文档、系统提示词、通用脚本不得绑定任何具体作品；作品素材、成片、专属提示词、专属脚本与迭代记录放在 `作品N/` 子文件夹（本地，gitignored）。当前本地示例为 `作品1/`。
- **不要接入网页、画布、Tailscale、大智创作平台或任何前端服务**；这些功能已删除。大智安装包/授权书/文娱岛 Skills 备份在 `local-backup/`（gitignored），不得恢复进仓库运行链路。
- 通用 Agent（Claude Code 等）通过**自然语言**驱动本仓库；用户给剧本/参考图/自然语言要求即可，Agent 按 `docs/agent-playbook.md` 分阶段执行。
- 使用本地/通用 Agent 编排；**不使用 Codex**，不安装/调用 Codex CLI / 插件。
- 仓库为开源公开仓库（Public，MIT License；`yhsun060421/minimax-h3-cloud`）；提交前仍必须确保无任何真实 API Key/Secret。

## 1. 目录规划（全部在项目内）

项目根：`D:\HuaweiMoveData\Users\Cabbage\Desktop\minimax-h3`

| 路径 | 用途 | 是否提交 |
|---|---|---|
| `README.md` | 通用架构总览、架构图、快速开始 | 提交 |
| `CLAUDE.md` / `AGENTS.md` | 通用系统提示词 / 通用 Agent 入口 | 提交 |
| `docs/` | 通用架构手册、Skill 内化、提示词重写器、补丁 | 提交 |
| `docs/assets/` | 通用 SVG 架构图（hero / architecture-v2 / optimization-path） | 提交 |
| `scripts/` | **通用**视频 Agent 流水线脚本（无网页/画布、无作品专属脚本） | 提交 |
| `tests/` | 通用自动化测试 | 提交 |
| `vendor/MiniMax-H3-Cloud/` | MiniMax H3 云端插件（只读上游） | 提交 |
| `vendor/MiniMax-H3-Prompt-Rewriter/` | H3 提示词重写器（MIT，只读上游） | 提交 |
| `assets/fonts/` | Ink V3 Hero 字体与许可 | 提交 |
| `.claude/skills/sound/` | 内嵌 sound skill（Freesound 音效搜索/下载） | 提交 |
| `scripts/sound_skill.py` | sound skill 通用封装（默认 CC0，项目内缓存） | 提交 |
| `config/` | 配置模板与 `config/README.md`；真实密钥文件 gitignored | 模板提交 |
| `tools/ffmpeg/bin/` | 本地 ffmpeg/ffprobe（约 210MB） | gitignored |
| `作品N/` | 具体作品（素材/项目数据/文档）；如 `作品1/`（作品脚本已删除） | gitignored |
| `data/` | 通用运行时/项目数据（默认 `data/film-projects/<work-id>/`） | gitignored |
| `local-backup/` | 软件安装包、授权书、Skills、`vendor/DazhiApp` 备份 | gitignored |
| `state/ logs/ outputs/ tmp/` | 运行时目录 | gitignored |

- 所有配置、缓存、临时文件放项目内；不写用户主目录或 `%APPDATA%`；临时文件放 `tmp/`，不得放配置/交付物。
- 不得在项目外创建项目文件、修改全局环境或安装全局包。
- 不得打印、回显、复制任何 API Key / Secret 到对话、日志或提交记录。
- 架构文档/系统提示词中不写任何具体作品的专属提示词、人物设定、服装、台词、时间码修复；这些内容属于作品档案。

## 2. 安全与 API Key 位置

- 真实密钥只写入 gitignored 本地配置或环境变量；仓库只提交 `*.example.json` 模板。完整说明见 `config/README.md`。
  - `config/compshare/config.json`：优云智算 `public_key` / `private_key`
  - `config/hualong/config.json`：火龙 API `apiKey`（GPT-Image-2.6 / HappyWan official）
  - `config/volcengine/config.json`：火山方舟 / 豆包语音 3.0 `apiKey` / `accessKeyId` / `secretAccessKey` / `speechApiKey`
  - `config/minimax-h3-cloud/config.json`：H3 云实例配置（不含 Key）
  - `config/tongyi/config.json`：通义（可选/旧实验）
  - `DEEPSEEK_API_KEY` 环境变量：提示词重写器 DeepSeek（`api_profiles.json` 只存环境变量名）
- 不得提交 `config/*/config.json`、`作品*/`、`local-backup/`、`data/`、`state/`、`logs/`、`outputs/`、`tmp/`、素材、`*.zip`、授权书、安装包、任何 Key。
- 修改 `vendor/` 上游必须记录到 `docs/patches.md`；保持向后兼容。

## 3. 云端资源纪律

- MiniMax H3 云端（优云智算）：默认 5090-64GB；用户明确要求更高算力/满血 BF16 时按用户指定实例；付费前先查实时库存、价格、余额；遇 `RetCode 226604 out of resources` 等库存恢复，不擅自新建替代规格。
- 默认任务结束立即关机 + 30 分钟兜底关机；**禁止 `--keep-running`**，除非用户明确要求保留实例；任务后确认 `stopped`。
- 已有 `prompt_id` 的失败任务只恢复原任务，不重复提交；已有成功产物用 `--resume`/manifest 复用，不重复付费。
- HappyWan official（火龙 API）：`resolution=720p`、`aspect_ratio=16:9`、duration 整数 4–45s；单实例付费任务串行；任务结束自动关机。

## 4. 通用一条龙工作流（自然语言入口）

详细操作手册见 `docs/agent-playbook.md`；内化 Skill 见 `docs/skills-internalized.md`。

1. **获取提示词和剧本**：读取用户剧本（DOCX/PDF/MD/TXT）、分镜、人物/场景/道具参考图与自然语言要求；保留原始文件；生成结构化 `project.json`（schema_version=2）。
2. **运行 Skill（已内化）**：路由 → 剧本→分镜提示词 → H3 提示词写作 → 导演/摄影规则 → 关键帧提示词引擎；产出镜头表、桥段、文字 cue、SFX 表、对白事件。
3. **构建 MiniMax 提示词**：用 `scripts/h3_prompt.py`（build / rewrite / check）输出 H3 官方三字段（`integrated_multimodal_description` / `overall_soundscape` / `non_diegetic_music`）或 Ref2VA 六段格式；禁字/字幕/标志/水印/叠加图形；非叙事音乐 `N/A`。
4. **生成**：关键帧/资产图（火龙 GPT-Image-2.6，4K 显式 `4096x2304`）→ MiniMax H3 云端或 HappyWan official 生成镜头与真实首尾帧桥段；`--resume` 续跑。
5. **制作特效、声音、字幕与合成**（通用工具在 `scripts/`；作品专属步骤由作品脚本实现）：
   - 剪辑/转场/裁剪：按 EDL 帧精确处理
   - 配音：豆包语音 3.0（固定角色声线 + 情绪 Inline Tag / instructions）
   - 配乐/SFX：**制作音效时必须先用 sound skill**（`scripts/sound_skill.py`，见 `docs/agent-playbook.md`）从 Freesound 搜索/下载 CC0 真实素材并记录 attribution；`scripts/film_v2_audio.py` 或作品脚本再混音（48kHz stereo，-14 LUFS / ≤ -1 dBTP）
   - 透明字效：Ink V3 Hero（`scripts/film_v2_ink.py` + `film_v2_ink.frag`，ProRes 4444 Alpha）
   - 字幕：按需使用透明字效或参考风格双语字幕
   - 最终合成：`scripts/film_v2_overlay.py compose`（基础画面 + 透明层 + 混音；不生成画布版）
6. **QC 与交付**：`scripts/film_v2_qc.py` 或作品 QC 脚本；成片、manifest、qc_report、预览联系表输出到作品输出目录。

## 5. 内化的通用优化路径（从多轮作品迭代沉淀，必须遵守）

> 这些是**通用工程原则**，适用于任何新作品；不得把某个具体作品的专属提示词/人物/台词/时间码写进架构。

1. **先剧本/Skill，后生成**：不把原始散文直接丢给 H3；先结构化镜头表与连续性。
2. **镜头级控制**：每镜明确时间区间、主动作、主运镜、焦段、轴线、焦点、出点转场；连续镜头不硬拆；段间用真实首尾帧 FL2VA 桥段，不夹断对白，端点记录 SHA256。
3. **三轨分离**：画面（H3/HappyWan）、声音（连续 BGM + 对白 + SFX + 环境）、透明字效（Ink/字幕）独立生成、独立质检、最终合成；H3 提示词禁止文字/水印/配乐。
4. **一致性写入提示词（通用化）**：
   - 按作品要求定义视角规则（如第一人称 POV 时写明 camera 即主角眼睛、除真实镜面外不出现主角脸）；
   - 人物参考图绑定身份/发型/服装；场景参考图只锁空间/光向/氛围，不做拼版首帧；
   - 道具、伤痕、服装、左右手等连续性写入提示词；
   - 用户指定的禁用元素/画面状态（如手机熄屏、不出现某物）必须写入对应镜头提示词；
   - 画幅、色调、时长、节奏等按用户要求全局统一。
5. **节奏与提示词重写**：用户要求压缩/改节奏时，逐镜重写动作节拍与交接描述（末 0.3s 前稳定），不只改时长数字。
6. **配音工程**：固定角色声线（同一角色同一 TTS 音色）；豆包 3.0 使用情绪 Inline Tag + instructions；按镜头时间窗合成；全部语音必须有字幕；旁白音量按**最终混音中的原声电平**校准，不按未混音 stem。
7. **配乐/音效**：一条连续 BGM，避免短循环重复节拍；按剧情分段变化；**制作音效前必须先使用 sound skill（`scripts/sound_skill.py`）在 Freesound 搜索并优先下载 CC0 真实素材**，记录 `attribution.json`；只有 sound skill 无合适素材或用户明确要求时才允许程序化合成；独立 SFX/ambient 分轨；低频音效需低通 + 长衰减 + 适度增益并做峰值限幅。
8. **字幕与透明层**：大字/重点词/片名用 Ink V3 Hero；参考风格字幕按字体度量校准（字体、字号、字距、阴影、位置）；字幕必须与画面剧情一致，**不一致宁可不加**；所有语音有字幕。
9. **剪辑修复用 EDL**：用户按时间码报 bug 时，用确定性 EDL 剪除/裁剪/xfade/acrossfade/慢放/黑场覆盖；保持帧精确与音频同步；每次修改重新合成、重做字幕/QC。
10. **QC 诚实**：自动检查 PASS 与人工听审/OCR/场景/声纹/桥段语义 pending 分开；总体 `INCOMPLETE` 不得写成通过；声纹/音频参考未实现不得声称支持。
11. **交付**：新版本用新目录/新文件名，不覆盖旧成片；输出成片 + manifest + qc_report + 预览；密钥与生成媒体不提交。

## 6. 作品目录约定

- 新作品建议建 `作品N/`（本地，gitignored），内含 `素材/`、`项目数据/`、`文档/`、`README.md`。
- 作品专属提示词、人物设定、台词、时间码修复记录放作品目录；通用架构只保留可复用工具与通用规则。
- 当前本地示例作品为 `作品1/`（第一个作品，使用通用架构制作；不随仓库提交）。

## 7. 测试与自检

- 新环境先运行 `.venv\Scripts\python.exe scripts\doctor.py`（只检查文件/程序存在，不打印密钥）。
- 运行单元测试：`.venv\Scripts\python.exe -m unittest discover -s tests -v`；修改脚本后至少跑受影响的测试与 QC。
- ffmpeg/ffprobe 位于 `tools/ffmpeg/bin/`（gitignored）或 PATH；Node 使用系统 Node.js 18+。
