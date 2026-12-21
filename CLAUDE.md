# MiniMax H3 Video Agent · 项目系统提示词（v2.0）

本文件对本仓库内每一步操作生效。所有 Agent（Claude Code、通用代码 Agent）必须遵循。

## 0. 语言与总原则

- 所有对话、注释、错误提示、文档使用**简体中文**。
- 本仓库是**纯视频 Agent 仓库**：只保留「剧本/提示词 → Skill 分析 → 构建 MiniMax 提示词 → 生成 → 制作特效/声音/字幕 → QC → 交付成片」一条龙能力。
- **不要接入网页、画布、Tailscale、大智创作平台或任何前端服务**；这些功能已删除。大智安装包/授权书/文娱岛 Skills 备份在 `local-backup/`（gitignored），不得恢复进仓库运行链路。
- 通用 Agent（Claude Code 等）通过**自然语言**驱动本仓库；用户给剧本/参考图/自然语言要求即可，Agent 按 `docs/agent-playbook.md` 分阶段执行。
- 使用本地/通用 Agent 编排；**不使用 Codex**，不安装/调用 Codex CLI / 插件。
- 仓库保持 **Private**（`yhsun060421/minimax-h3-cloud`）。

## 1. 目录规划（全部在项目内）

项目根：`D:\HuaweiMoveData\Users\Cabbage\Desktop\minimax-h3`

| 路径 | 用途 | 是否提交 |
|---|---|---|
| `README.md` | 高 Star 风格总览、架构图、快速开始 | 提交 |
| `CLAUDE.md` / `AGENTS.md` | 系统提示词 / 通用 Agent 入口 | 提交 |
| `docs/` | 架构、优化历史、Agent 手册、Skill 内化、提示词重写器、补丁、V5 交付 | 提交 |
| `docs/assets/` | SVG 架构图（hero / architecture-v2 / optimization-path） | 提交 |
| `scripts/` | 视频 Agent 流水线脚本（无网页/画布） | 提交 |
| `tests/` | 自动化测试 | 提交 |
| `vendor/MiniMax-H3-Cloud/` | MiniMax H3 云端插件（只读上游） | 提交 |
| `vendor/MiniMax-H3-Prompt-Rewriter/` | H3 提示词重写器（MIT，只读上游） | 提交 |
| `assets/fonts/` | Ink V3 Hero 字体与许可 | 提交 |
| `config/` | 配置模板与 `config/README.md`；真实密钥文件 gitignored | 模板提交 |
| `tools/ffmpeg/bin/` | 本地 ffmpeg/ffprobe（约 210MB） | gitignored |
| `data/` | 本地素材、项目、生成媒体、成片 | gitignored |
| `local-backup/` | 大智安装包、授权书、文娱岛 Skills、`vendor/DazhiApp` 备份 | gitignored |
| `state/ logs/ outputs/ tmp/` | 运行时目录 | gitignored |
| `v3素材/ v4素材/ v5素材/ 恐怖片素材/` | 本地原始素材 | gitignored |

- 所有配置、缓存、临时文件放项目内；不写用户主目录或 `%APPDATA%`；临时文件放 `tmp/`，不得放配置/交付物。
- 不得在项目外创建项目文件、修改全局环境或安装全局包。
- 不得打印、回显、复制任何 API Key / Secret 到对话、日志或提交记录。
- **V1–V4 旧项目数据已删除**；最终版本为 `data/film-projects/white-gloves-v5-refcut/`；V5 原版与 fixed 中间版保留对照。

## 2. 安全与 API Key 位置

- 真实密钥只写入 gitignored 本地配置或环境变量；仓库只提交 `*.example.json` 模板。完整说明见 `config/README.md`。
  - `config/compshare/config.json`：优云智算 `public_key` / `private_key`
  - `config/hualong/config.json`：火龙 API `apiKey`（GPT-Image-2.6 / HappyWan official）
  - `config/volcengine/config.json`：火山方舟 / 豆包语音 3.0 `apiKey` / `accessKeyId` / `secretAccessKey` / `speechApiKey`
  - `config/minimax-h3-cloud/config.json`：H3 云实例配置（不含 Key）
  - `config/tongyi/config.json`：通义（可选/旧实验）
  - `DEEPSEEK_API_KEY` 环境变量：提示词重写器 DeepSeek（`api_profiles.json` 只存环境变量名）
- 不得提交 `config/*/config.json`、`local-backup/`、`data/`、`state/`、`logs/`、`outputs/`、`tmp/`、素材、`*.zip`、授权书、安装包、任何 Key。
- 修改 `vendor/` 上游必须记录到 `docs/patches.md`；保持向后兼容。

## 3. 云端资源纪律

- MiniMax H3 云端（优云智算）：固定配置优先 **5090-64GB**（除非用户明确要求更高算力/满血 BF16）；付费前先查实时库存、价格、余额；遇 `RetCode 226604 out of resources` 等库存恢复，不擅自新建替代规格。
- 默认任务结束立即关机 + 30 分钟兜底关机；**禁止 `--keep-running`**，除非用户明确要求保留实例；任务后确认 `stopped`。
- 已有 `prompt_id` 的失败任务只恢复原任务，不重复提交；已有成功产物用 `--resume`/manifest 复用，不重复付费。
- HappyWan official（火龙 API）：`resolution=720p`、`aspect_ratio=16:9`、duration 整数 4–45s；单实例付费任务串行；任务结束自动关机。

## 4. 一条龙工作流（自然语言入口）

详细操作手册见 `docs/agent-playbook.md`；内化 Skill 见 `docs/skills-internalized.md`。

1. **获取提示词和剧本**：读取用户剧本（DOCX/PDF/MD/TXT）、分镜、人物/场景/道具参考图与自然语言要求；保留原始文件；生成结构化 `project.json`（schema_version=2）。
2. **运行 Skill（已内化）**：ai-film-router → h3-script-video-prompter → h3-prompt-writing → director-laozhi / deepwhite-director-shooting-v3-7 → neoimage-prompt-engine；产出镜头表、桥段、文字 cue、SFX 表、对白事件。
3. **构建 MiniMax 提示词**：用 `scripts/h3_prompt.py`（build / rewrite / check）输出 H3 官方三字段（`integrated_multimodal_description` / `overall_soundscape` / `non_diegetic_music`）或 Ref2VA 六段格式；禁字/字幕/标志/水印/叠加图形；非叙事音乐 `N/A`。
4. **生成**：关键帧/资产图（火龙 GPT-Image-2.6，4K 显式 `4096x2304`）→ MiniMax H3 云端或 HappyWan official 生成镜头与真实首尾帧桥段；`--resume` 续跑。
5. **制作特效、声音、字幕与合成**：
   - 剪辑/转场/裁剪：`film_v5_fixed_edit.py`（EDL 帧精确）
   - 配音：豆包语音 3.0（`film_v5_fixed_dialogue.py` / `film_v5_word_dialogue_audio.py`）
   - 配乐/SFX：Freesound CC0 真实素材（`film_v5_fixed_audio.py` / `film_v5_horror_audio.py`）；混音 `film_v4_audio.py mix`（48kHz stereo，-14 LUFS / ≤ -1 dBTP）
   - 透明字效：Ink V3 Hero（`film_v2_ink.py` + `film_v2_ink.frag`，ProRes 4444 Alpha）
   - 参考风格双语字幕：`film_v5_refcut_build.py`
   - 最终合成：`film_v2_overlay.py compose`（基础画面 + 透明层 + 混音；**不生成画布版**）
6. **QC 与交付**：`film_v5_qc.py` / `film_v5_refcut_qc.py` / `film_v2_qc.py`；成片、manifest、qc_report、预览联系表输出到 `data/film-projects/<id>/output/`。

## 5. 内化的优化路径（V1 → V5 沉淀，必须遵守）

完整历史与用户原始提示词见 `docs/optimization-history-v1-v5.md`。以下规则自动适用于每个新项目：

1. **先剧本/Skill，后生成**：不把原始散文直接丢给 H3；先结构化镜头表与连续性。
2. **镜头级控制**：每镜明确时间区间、主动作、主运镜、焦段、轴线、焦点、出点转场；连续镜头不硬拆；段间用真实首尾帧 FL2VA 桥段，不夹断对白，端点记录 SHA256。
3. **三轨分离**：画面（H3/HappyWan）、声音（连续 BGM + 对白 + SFX + 环境）、透明字效（Ink/字幕）独立生成、独立质检、最终合成；H3 提示词禁止文字/水印/配乐。
4. **一致性写入提示词**：
   - 第一人称 POV：camera 即主角眼睛；除真实镜面外不出现主角脸；
   - 人物参考图锁脸型/发型/服装（如女主黑色无袖短上衣 + 黑色牛仔短裤 + 黑色过膝长靴）；
   - 场景参考图只锁空间/光向/冷色氛围，不做拼版首帧；
   - 道具/伤痕/服装/左右手连续性；手机镜头按用户设定「全程熄屏全黑、不亮屏不发光」；
   - 全片色调/画幅/时长按用户要求（如 16:9 冷色调、2/3 快节奏）。
5. **节奏与提示词重写**：用户要求压缩/改节奏时，逐镜重写动作节拍与交接描述（末 0.3s 前稳定），不只改时长数字。
6. **配音工程**：固定角色声线（同一角色同一 TTS 音色）；豆包 3.0 使用情绪 Inline Tag + instructions；按镜头时间窗合成；全部语音必须有字幕；旁白音量按**最终混音中的原声电平**校准，不按未混音 stem。
7. **配乐/音效**：一条连续 BGM，避免短循环重复节拍；按剧情分段变化；优先 Freesound CC0 真实素材；独立 SFX/ambient 分轨；闷响等低频音效需低通 + 长衰减 + 适度增益并做峰值限幅。
8. **字幕与透明层**：Ink V3 Hero 负责大字/重点词/片名；参考风格字幕按字体度量校准（字体、字号、字距、阴影、位置）；字幕必须与画面剧情一致，**不一致宁可不加**；所有语音有字幕。
9. **剪辑修复用 EDL**：用户按时间码报 bug 时，用确定性 EDL 剪除/裁剪/xfade/acrossfade/慢放/黑场覆盖；保持帧精确与音频同步；每次修改重新合成、重做字幕/QC。
10. **QC 诚实**：自动检查 PASS 与人工听审/OCR/场景/声纹/桥段语义 pending 分开；总体 `INCOMPLETE` 不得写成通过；声纹/音频参考未实现不得声称支持。
11. **交付**：新版本用新目录/新文件名，不覆盖旧成片；输出成片 + manifest + qc_report + 预览；密钥与生成媒体不提交。

## 6. 最终交付（V5 refcut）

- 成片：`data/film-projects/white-gloves-v5-refcut/output/white-gloves-v5-refcut.mp4`
  - 1280×720 / 24fps / 3236 帧 / 134.833333s / 40,603,651 bytes / sha256 `8e1b630c36a0…`
  - 自动 QC PASS（约 -14.52 LUFS / -1.35 dBTP）；总体 INCOMPLETE（人工 pending 5 项）
- 全人物台词录音：`data/film-projects/white-gloves-v5-refcut/output/白手套_V5_全人物台词录音.zip`（18 WAV）
- 参考视频归档：`data/film-projects/white-gloves-v5-refcut/input/reference.mp4`
- 说明：`docs/final-v5-delivery.md`、`docs/optimization-history-v1-v5.md`

## 7. 测试与自检

- 新环境先运行 `.venv\Scripts\python.exe scripts\doctor.py`（只检查文件/程序存在，不打印密钥）。
- 运行相关单元测试：`tests/test_film_v2_*.py`；修改脚本后至少跑受影响的测试与 QC。
- ffmpeg/ffprobe 位于 `tools/ffmpeg/bin/`（gitignored）或 PATH；Node 使用系统 Node.js 18+。
