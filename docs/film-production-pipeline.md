# V2 影视宣传片生产架构

本项目按根目录 `AGENT_GUIDE_HORROR_TRAILER_V2.md` 执行。第一版已归档在 `data/film-projects/white-gloves/` 和 `outputs/白手套-4K成片.mp4`。新版使用 `white-gloves-v2` 独立目录和新画布，禁止复用第一版生成的关键帧、提示词、视频、声音和其他中间产物。

## 制作与依赖

1. 从原始 PDF 和人物图重新分析。应用 `ai-film-router`、`h3-script-video-prompter`、`h3-prompt-writing`、`director-laozhi`、`deepwhite-director-shooting-v3-7`、`neoimage-prompt-engine` 的相关规范。每个 Skill 的源文件哈希进入项目溯源。
2. 制作 schema_version=2 的镜头表。每个镜头含时间、景别、动作、运镜、焦段、轴线、焦点和出点转场。单一连续镜头保持完整。
3. 全新生成 20 张 4096×2304 首尾关键帧。原始人物图只负责身份，场景、服装、姿态按新分镜描述，避免把参考图的多视图布局带入画面。
4. 生成十个 H3 叙事片段。三字段提示词包含全部段内镜头。禁止生成文字，非叙事音乐为 N/A，仅保留现场音和指定对白。
5. 从实际成片按解码帧号抽取真实首尾帧，再生成九个 H3 过渡桥段。桥段含一个主运镜和一个主效果，不夹断台词。端点和视频均记录 SHA256，源片重生成会使桥段失效。
6. 精确整理成 24fps 时间线。叙事片段 106 秒，桥段 18 秒，总长 124 秒，所有主要节点处于 120BPM 的半秒节拍网格。桥段端点重复帧按清单裁剪，不用直接硬切替代桥段。
7. 并行生成一条连续原创恐怖配乐、独立环境与转场 SFX、血色文字透明层。依次强化不协和弦乐纹理、低频脉冲、机械节奏、反向渐强、突然留白与最终冲击。
8. 独立输出 V1 基础画面、A1 混音、V2 透明层。后者使用定制程序逐帧绘制烟雾、墨迹扩散、乳胶般拉伸、滴落粒子和局部故障。中文文字由本机字体绘制，不调用 H3 出字。
9. 最终合成、抽帧、音频响度检测、文字与身份复核。发布新画布，第一版画布不变。

## 模块与命令

- `scripts/plan_white_gloves_v2.py` 编写独立的新分镜、角色声音策略、提示词、桥段、文字与 SFX 时间表。已有 V2 生成素材时勿随意改写项目计划。
- `scripts/film_v2_core.py --project white-gloves-v2 validate` 为非付费门禁。
- 核心动作包括 `keyframes`、`shots`、`boundaries`、`bridges`、`assemble-picture`、`qc`，支持 `--resume`、`--only` 和 `--dry-run`。
- `scripts/film_v2_audio.py --project white-gloves-v2 prepare` 生成完整原创声音设计。`mix` 保留 H3 叙事音频，合入配乐、SFX 与环境，做避让与双遍响度归一化。
- `scripts/film_v2_overlay.py` 提供预览、透明层独立渲染与最终合成，具体选项见其 `--help`。
- 付费前必须运行 validate 和本地单元测试，确认云端实时价格、余额与实例状态。图像并发默认三，单实例 H3 任务串行，每次自动关机。

## 声音边界与验收诚实性

H3 CLI 目前没有音频参考参数。Speaker ID 无法保证声线。本版让每个有台词角色只出现一次原生声音表演，避免同角色被不同 H3 任务重新采样。S1 来自 s10，S2 来自 s08，S3 来自 s09。参考音由这些实际输出提取，作为溯源和复核资料。此方案没有实现参考音条件生成，不能声称完成声音克隆或跨片段说话人嵌入相似度验证。若进一步扩展多次对白，应先实现并小样验证真实音频参考，或取得用户确认后使用统一配音与口型方案。

BGM 只用一条连续原创母带。配乐以确定性的 NumPy/SciPy 合成实现，所有音符与音效均来自新计算，无外部采样许可问题。节拍设计网格和实测音频分析必须区分。目标为 48kHz stereo、约 -14 LUFS、真峰值不高于 -1 dBTP。原生片段是否残留配乐、台词是否正确和音色是否合适仍需听感检查，未完成项保持 pending。

## 数据与复现

新版目录包含 `project.json`、`prompts/`、`keyframes/`、`clips/`、`bridges/`、`frames/boundaries/`、`audio/`、`text/overlay/`、`timeline.json`、`manifests/` 和 `output/`。生成前后记录输入、提示词、设置、文件哈希、帧号与输出路径。哈希一致才允许续跑复用本版成果。模型本身随机性与程序层可复现分开记录。

## 分辨率、限制与安全

图像模型采用本地配置中的火龙 API，密钥不进入文档、日志或 Git。H3 运行时限制为单次 2–15 秒和 0.2–1MP，超过 13 秒时使用保守的 0.8MP，其他片段默认 0.98MP。交付 3840×2160，H3 底片经过升采样，不能声称原生 4K 视频。

透明层应有真实 Alpha、中文字体清晰、独立可重渲染。最终画面、声音与文字均以实测质检为准。OCR、听感、音色相似度等尚未检查时禁止伪造通过。

GitHub 保持 Private。`config/hualong/`、云端凭证、data、state、logs、原始素材、授权书及应用资源不提交。网站在家用电脑运行，模型在优云运行。云端关机后网站与已发布作品仍可访问。

## Ink V3 Hero：大字动态恐怖文字/光学元素重制

- 视觉层为独立透明轨 `text/overlay/overlay_ink_v3_hero.mov`，程序入口 `scripts/film_v2_ink.py` / GLSL `scripts/film_v2_ink.frag`，ProRes 4444 Alpha；H3 底片和 V2 旧版成片只读保留。
- 14 个 cue 按镜头单独校准：双倍栅格超采样、更大书法主文字、重点字真正切换另一款字体/加字级/换色，湿墨逐笔生长、边缘高光、侵蚀/碎裂，外围雾、颗粒灰烬、划痕和桥段脉冲。末尾《白手套》片名与副句分区。
- 字库及 OFL 许可保存在 `assets/fonts/`。渲染依赖加入 `moderngl==5.13.0`。
- 合成输出不得覆盖 `white-gloves-4k-v2.mp4`；V3 使用新名字 `white-gloves-4k-v2-ink-v3-hero.mp4` 及画布版 `white-gloves-4k-v2-ink-v3-hero-canvas.mp4`。
- 发布时只走正常画布媒体 API，并用 `canvas-ink-v3-hero-state.json` 创建独立 scope；随后在网页工作台为新 scope 新建画布，用 UI 正常导入 `canvas-ink-v3-hero-export.json`，不写浏览器数据库。
- cue/alpha 检查通过后仍需注明未自动完成的人工逐镜审片项目；不得把抽帧联系表等同于全片人工审核。


### Hero 字版（2026-12-17）

- 用户反馈上一版文字字号和字形强调不足；已将每字独立按常规/强调字形绘制，强调关键词切换另一字体、放大并区别颜色，片名整体增大。书法字先 2× 栅格绘制再高质量缩小；增加冷暖黑描边、字形撕裂/扰动与方向式墨迹显现。
- 恢复 14 条剧本文案后重渲，生成独立 `overlay_ink_v3_hero.mov`、`white-gloves-4k-v2-ink-v3-hero.mp4`、`white-gloves-4k-v2-ink-v3-hero-canvas.mp4`，不覆盖上一版。
- 新版画布采用独立 `canvas-ink-v3-hero-state.json` / `canvas-ink-v3-hero-export.json`。确认通过网页 UI 导入并能播放后才标为画布完成。
