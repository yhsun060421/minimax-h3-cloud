# Skill 驱动影视长视频生产流水线（剧本 + 人物建模图 → 4K 关键帧 → MiniMax H3 多段视频 → 画布）

本流水线把「剧本 + 人物建模图片」到「约 2 分钟高清晰度成片 + 画布更新」串成可重复执行的架构。

## 0. 安全与前提

- GitHub 仓库 `yhsun060421/minimax-h3-cloud` 已确认是 **Private**。
- 火龙 API 凭证保存在 `config/hualong/config.json`（已加入 `.gitignore`），禁止打印、提交或写入日志。
- 人物素材与剧本在 `恐怖片素材/`（已忽略提交，仅本地使用）。
- 授权范围：大智创作平台仅限非商业教学 / 课堂 / 学习研究（见项目根目录授权书）。

## 1. 总体流程

```text
剧本文件 + 人物建模图
  │
  ├─ [1] Skill 分析（先走 skill，再交给模型）
  │      vendor/AI-Film-Skills/.../skills/
  │      ├─ ai-film-router                项目入口与阶段路由
  │      ├─ h3-script-video-prompter      剧本 → 5–15s 分段、气闸缓冲、审核
  │      ├─ h3-prompt-writing             官方 H3 三段式 / 六段式写法
  │      ├─ deepwhite-director-shooting-v3-7 / director-laozhi  导演镜头、景别、轴线、表演
  │      └─ neoimage-prompt-engine        建图/改图提示词六段式与参考图分工
  │      → 输出：镜头表 + 每段 H3 提示词 + 每段首尾关键帧提示词
  │
  ├─ [2] 4K 首尾关键帧生成（火龙 GPT-Image-2.6）
  │      scripts/hualong_image.py / scripts/film_pipeline.py keyframes
  │      人物建模图作为 identity 参考（/v1/images/edits），显式 4096x2304（16:9 4K）
  │      每段生成 first/last 两张关键帧，用于 FL2VA 首尾帧生视频与跨段衔接
  │
  ├─ [3] MiniMax H3 提示词构建
  │      scripts/h3_prompt.py / h3-script-video-prompter 规则
  │      每段含 integrated_multimodal_description / overall_soundscape / non_diegetic_music
  │      Speaker ID 全片固定，台词放 <d>[Chinese] ...</d>，英文描述
  │
  ├─ [4] MiniMax H3 云端生成（多段 2–15s）
  │      scripts/film_pipeline.py videos
  │      逐段调用 h3-cloud.mjs generate --first-frame-image --last-frame-image
  │      自动开机 → 生成 → 下载 → 自动关机；每段约 1–3 分钟
  │
  ├─ [5] 拼接与成片
  │      scripts/film_pipeline.py assemble
  │      ffmpeg concat 全部片段 + 2 秒黑底白字片名
  │      4K (3840x2160) lanczos 升采样 + 轻锐化，H.264 + AAC
  │
  └─ [6] 回写大智画布
         关键帧、分段视频、最终成片上传 /api/canvas/media 并通过画布节点展示
```

## 2. 关键命令

```powershell
# 1) 批量生成全部段落的 4K 首尾关键帧（3 并发）
.venv\Scripts\python.exe scripts\film_pipeline.py keyframes --project white-gloves --workers 3 --resume

# 单张关键帧（可指定人物参考图）
.venv\Scripts\python.exe scripts\hualong_image.py --prompt-file tmp\prompt.txt --output data\film-projects\white-gloves\keyframes\s01_first.png --size 4096x2304 --model gpt-image-2.6-free --ref 恐怖片素材\微信图片_20261216161258_121_1165.png

# 2) 逐段生成 MiniMax H3 视频（自动使用首尾帧）
.venv\Scripts\python.exe scripts\film_pipeline.py videos --project white-gloves

# 只跑某几段
.venv\Scripts\python.exe scripts\film_pipeline.py videos --project white-gloves --only s01,s02

# 3) 拼接 + 4K 输出
.venv\Scripts\python.exe scripts\film_pipeline.py assemble --project white-gloves

# 4) 确认云端实例已关机
powershell -ExecutionPolicy Bypass -File scripts\h3.ps1 cloud status --config config\minimax-h3-cloud\config.json
```

## 3. 项目数据布局

```text
data/film-projects/<project-id>/
├── project.json          # 分段、时长、首尾关键帧提示词、H3 提示词、人物参考图映射
├── keyframes/            # <seg>_first.png / <seg>_last.png（4096x2304 4K）
│   └── manifest.json
├── prompts/              # <seg>.txt（H3 三段式提示词）
├── clips/<seg>/          # 每段 H3 生成产物与 h3-cloud 日志
│   └── manifest.json
└── output/               # 拼接后的 4K 成片、concat.txt、片名卡
```

## 4. Skill 规则摘要（实际生效部分）

- **分段**：按剧本时间戳切分为 5–15 秒独立段落；长段可多镜头；段间用 `===` 分隔。
- **一致性**：每段首次出现角色重述完整外观；Speaker ID 全片固定（如林默 S1、妻子 S2、刑警 S3）；
  段间通过「气闸缓冲法」在前 2 秒保持构图与微小动作，避免串联画面崩坏。
- **景别与镜头**：明确远/中/近景、推拉摇移、机位与轴线；一个镜头只设一个主动作/主动机运动。
- **关键帧衔接**：每段生成 first/last 关键帧，作为 H3 FL2VA 首尾帧；相邻段尾帧与下一段首帧保持相同
  人物状态、道具状态、光线与场景锚点，解决 MiniMax H3 单次 2–15 秒无法直接生成 2 分钟长片的问题。
- **音频**：`overall_soundscape` 写环境音/动作音，`non_diegetic_music` 只写乐器、速度、节奏与动态，不写抽象情绪词。

## 4.1 分段与衔接硬规则（必须遵守）

1. **只能按剧本镜头硬切点分段**：一个独立镜头不能被拆到两个 15 秒片段里；每段 5–15 秒，段内可含多个完整镜头。
2. 如果确实必须把一个连续镜头拆开，则**后一段首帧必须使用前一段尾帧的同一张关键帧图片**（同一文件/同一 URL，不得重新生图），否则禁止拆分。
3. 相邻片段只有在镜头切点处才能硬切；跨段不得让同一角色/道具状态发生不可解释跳变。
4. **语音必须保留**：H3 每段原生生成音频（对白/旁白/音景/配乐），拼接时使用 ffmpeg 保留 AAC 音频流；最终成片校验存在 audio stream。
5. 当前《白手套》按原始镜头硬切点拆为 10 段（15+13+14+13+8+15+12+13+7+15 = 125 秒），全部边界均在镜头硬切点。

## 5. 生图模型说明

- 默认 `config/hualong/config.json` 指向 `https://api.hualong-ai.com`，模型 `gpt-image-2.6-free`。
- 实测 2026-12-16：`gpt-image-2.6-flare-official` 在 `4096x2304` 下上游返回 502；`gpt-image-2.6-free`
  在 `4096x2304` 返回 4K 图片（4096x2304，PNG 约 10MB，约 40 秒/张），且 `/v1/images/edits`
  支持上传人物建模参考图保持身份。模型与尺寸可在 `project.json` 的 `image` 字段调整。
- `"4K"` 字符串不被上游接受，必须写显式像素尺寸（16:9 用 `4096x2304` 或 `3840x2160`）。


## 6. 首个落地项目：《白手套》AI 短剧宣传片（2026-12-17 完成）

- 输入：`恐怖片素材/《白手套》AI短剧宣传片修改版.pdf`（约 2 分 05 秒）+ 两张人物建模图（林默 / 妻子）。
- Skill 产物：10 段镜头硬切分段（15+13+14+13+8+15+12+13+7+15 = 125 秒），不拆单一镜头；每段含完整三段式 H3 提示词。
- 关键帧：19 张 GPT-Image-2.6 4K 首尾关键帧（4096×2304）→ `data/film-projects/white-gloves/keyframes/`。
- 视频：10 段 MiniMax H3 FL2VA 生成（每段含原生 AAC 对白/音景/配乐），云实例生成结束已确认 `stopped`。
- 母版成片：`outputs/白手套-4K成片.mp4`（3840×2160，24fps，H.264 + AAC，2 分 10 秒含 2 秒片名卡，约 290 MiB）；
  画布播放版 `data/film-projects/white-gloves/output/white-gloves-4k-canvas.mp4`（189 MiB，< 256 MiB 上传限制）。
- 画布：`AhlAdVNvICph3SKi5ovyR` 已写入 19 个关键帧节点、10 个分段成片节点、1 个最终 4K 成片节点与 1 个制作说明节点（共 32 节点，画布本地持久化已验证）。
- 画布入口：`http://100.108.46.6:3000/app/workspace?mode=canvas&project=058ec7ff-61d3-417f-abab-1a808f978c23&scopeId=a86574f2-c829-4a15-8c67-56f5bfd0ec03`。
