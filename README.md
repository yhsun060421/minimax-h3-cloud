# MiniMax H3 云端视频生成 · 项目说明

本地用 **orca 多 Agent 架构 + deepseekv4.1Flash1214** 调度 **优云智算** 的云端 GPU（RTX 5090 · 64GB 系统内存配置），
使用官方 `ComfyUI基础镜像纯净版0.33.0_5090` 与 MiniMax H3 Turbo 8-step 工作流生成高清视频。
不依赖 Codex。

> 说明：原方案推荐的 5090-96GB 在所有可用区当时无库存，经用户确认改用插件自带的 5090-64GB 候选配置
> （实时约 ¥3.87/小时）；GitHub 仓库：https://github.com/yhsun060421/minimax-h3-cloud

## 目录结构

```
minimax-h3/
├── MiniMax-H3-本地多Agent视频生成方案.pdf   # 方案文档（交付物）
├── README.md                    # 本说明
├── CLAUDE.md                    # 每一步必须遵循的目录/费用/操作规则
├── .venv/                       # 项目内 Python 环境（CompShare CLI）
├── config/
│   ├── compshare/config.json    # 优云智算凭证（含密钥，勿外传）
│   └── minimax-h3-cloud/config.json  # 插件配置（5090-96GB + 实例 ID）
├── data/
│   └── minimax-h3-cloud/outputs/     # 生成的视频与任务 manifest
├── state/minimax-h3-cloud/      # 运行状态
├── docs/
│   ├── patches.md               # 对上游插件的本地补丁说明（Windows 引号、ComfyUI 鉴权、价格上限）
│   ├── prompt-rewriter.md       # 提示词重写器（普通提示词 → H3 官方格式）部署与使用说明
│   ├── dazhi-web.md             # 大智创作平台 Web 化、云端 H3 桥接、补丁与测试记录
│   └── 队友使用指南-大智画布.md  # 队友 Tailscale 安装与网页画布访问说明
├── config/comfyui-user/minimax_h3_rewriter/  # 提示词重写器 provider 配置与官方写作指南
├── logs/                        # 操作日志
├── outputs/                     # 成片归档（可选）
├── scripts/
│   ├── env.ps1 / env.sh         # 把全部配置重定向到本项目目录
│   ├── h3.ps1 / h3.sh           # 插件入口封装（onboard / provision / cloud）
│   ├── h3_prompt.py             # 提示词重写器本地 CLI（profiles / guides / build / rewrite / check）
│   ├── h3-prompt.ps1 / .sh      # 提示词重写器封装入口
│   ├── dazhi_proxy.mjs          # 大智网页反代（Tailscale → 本地 8191）与浏览器 polyfill
│   ├── h3_minimax_bridge.mjs    # 大智 MiniMax Video-V2 协议桥（18900 → h3-cloud.mjs）
│   ├── start/stop/status-dazhi-stack.ps1  # 大智 Web 栈启停与状态
│   └── comfy_shim/folder_paths.py  # 无 ComfyUI 的路径兼容层
├── tmp/                         # 临时文件（可随时清空）
└── vendor/
    ├── MiniMax-H3-Cloud/        # 上游云端生成插件源码
    ├── MiniMax-H3-Prompt-Rewriter/  # 提示词重写器源码（MIT，v0.38.0）
    └── DazhiApp/                # 大智创作平台解包应用（本地 Web 化；体积大，gitignore）
```

## 提示词重写（普通提示词/剧本 → H3 官方格式）

队友给来的剧本/分镜/普通提示词，提交云端生成前先用提示词重写器转换并校验：

```powershell
# 方式一：交给本地 deepseekv4.1Flash1214（build 生成 system/user prompt）
.\scripts\h3-prompt.ps1 build --prompt-file tmp\draft.txt --task T2VA --duration 10 --aspect-ratio 16:9

# 方式二：调用 DeepSeek API（需设置 $env:DEEPSEEK_API_KEY）
.\scripts\h3-prompt.ps1 rewrite --prompt-file tmp\draft.txt --task T2VA --duration 10 --aspect-ratio 16:9 --profile deepseek

# 校验提示词
.\scripts\h3-prompt.ps1 check --prompt-file data\prompt-rewriter\xxx\prompt.txt --task T2VA --duration 10
```

详细说明见 `docs/prompt-rewriter.md`。

## 大智创作平台网页画布（Tailscale + MiniMax H3 云端）

本机部署了大智创作平台的 Web 版，供 Tailscale 内网队友打开无限画布，并把画布/云端视频模型接到优云 MiniMax H3：

- 网页入口（Tailscale 内网）：`http://100.108.46.6:3000/app/workspace?mode=canvas`
- 项目直达（MiniMax H3 短剧画布）：
  `http://100.108.46.6:3000/app/workspace?mode=canvas&project=058ec7ff-61d3-417f-abab-1a808f978c23&scopeId=a86574f2-c829-4a15-8c67-56f5bfd0ec03`
- 队友须知：`docs/队友使用指南-大智画布.md`
- 架构/端口/本地补丁/排障：`docs/dazhi-web.md`
- 2 秒测试成片：`outputs/MiniMax-H3-2s-test.mp4`（画布节点 `dz-h3-test-2s`，云实例已确认 `stopped`）
- 授权依据：项目根目录《大智创作平台-著作权授权书》，仅限非商业教学/课堂/学习研究；原件不提交 GitHub。

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start-dazhi-stack.ps1
powershell -ExecutionPolicy Bypass -File scripts\status-dazhi-stack.ps1
powershell -ExecutionPolicy Bypass -File scripts\stop-dazhi-stack.ps1
```

## V2 恐怖片宣传片生产

先按 `AGENT_GUIDE_HORROR_TRAILER_V2.md` 和影视 Skill 处理原始剧本及人物图，生成可校验的结构化镜头、关键帧、桥段、声音与文字时间表。

```text
原始剧本 + 人物图
  → Skill 导演分析 → V2 镜头表和时间线 → 非付费校验
  ├─ 全新 4K 首尾关键帧 → H3 叙事片段
  │    → 抽取实际首尾帧 → H3 FL2VA 过渡桥段 → V1 基础画面
  ├─ 一条原创连续配乐 + 节拍图 + 独立 SFX + 叙事音频 → A1 混音
  └─ 定制逐帧血色文字、烟雾、墨迹和故障 → V2 透明动效层
  → V1 + A1 + V2 → 4K 成片 → 实测质检 → 独立新画布
```

本次项目为 `white-gloves-v2`，124 秒。叙事片段总长 106 秒，九个桥段共 18 秒。V1 `white-gloves` 及其全部生成素材保持归档，不参与本次制作。当前 H3 底片约 1MP，4K 交付包含升采样，关键帧和文字层单独记录真实尺寸。

段内镜头按动作和运镜切换，段间必须使用由真实成片端点生成的桥段。H3 显式关闭非叙事音乐、禁止文字和水印，保留现场音频。文字和恐怖动效由代码透明层承担。单一连续镜头仍禁止随意拆分。

```powershell
.venv/Scripts/python.exe scripts/plan_white_gloves_v2.py
.venv/Scripts/python.exe scripts/film_v2_core.py --project white-gloves-v2 validate
.venv/Scripts/python.exe scripts/film_v2_audio.py --project white-gloves-v2 prepare
.venv/Scripts/python.exe scripts/film_v2_core.py --project white-gloves-v2 keyframes --workers 3 --resume
.venv/Scripts/python.exe scripts/film_v2_core.py --project white-gloves-v2 shots --workers 1 --resume
.venv/Scripts/python.exe scripts/film_v2_core.py --project white-gloves-v2 bridges --workers 1 --resume
.venv/Scripts/python.exe scripts/film_v2_core.py --project white-gloves-v2 assemble-picture
```

透明层、混音、合成和质检说明见 `docs/film-production-pipeline.md`。独立模块可并行运行，桥段遵守真实端点依赖，单 GPU 付费任务通过排队及自动关机保护资源。


### 《白手套》V2 当前交付

V2 4K 成片：`data/film-projects/white-gloves-v2/output/white-gloves-4k-v2.mp4`（124 秒）；独立画布 ID `YWUfZ-XUW_vKRxl174UKg`，本机入口 `http://127.0.0.1:8191/canvas/YWUfZ-XUW_vKRxl174UKg`。画布当前 46 个节点。自动化 QC 为 PASS；整体报告为 INCOMPLETE，人工听审、OCR/伪字和场景审查尚待完成。详情见 `docs/film-v2-execution.md` 与 `docs/film-v2-canvas.md`。

## 已完成配置

- [x] CompShare CLI 安装于 `.venv`（`compshare.exe` 0.5.11）
- [x] 优云智算凭证写入 `config/compshare/config.json`（profile：`minimax-h3`）
- [x] 插件配置写入 `config/minimax-h3-cloud/config.json`（资源：`5090-64gb`）
- [x] 5090-64GB 实例创建并完成 MiniMax H3 Runtime 部署验证（实例 ID：`cpod-1yygm8s7z9o4`）
- [x] 端到端跑通：文生视频 · 16:9 · 2 秒 · 0.2MP → 成片已下载（`data/minimax-h3-cloud/outputs/h3-20261216052701-66f4327b/`）
- [x] 实例已关机，按量计费停止；状态 `stopped`，可随时充值后直接生成
- [x] 已适配优云 ComfyUI 0.33.0 镜像的 Bearer 鉴权与 Windows 远程命令（见 `docs/patches.md`）
- [x] 大智创作平台解包并封装为 Tailscale 网页（3000→8191，含 8190 网关与 18900 云视频桥）
- [x] 大智云端视频模型接入 MiniMax H3，画布内完成 2 秒测试视频（5 秒级参数校验已放宽到 2 秒），云实例已 `stopped`

## 日常使用（充值后直接生成）

> 优云智算余额不足时，先在 https://console.compshare.cn/ 充值。
> 只要账户有余额，执行下面任一命令即可：脚本会自动开机、准备 Runtime、生成、下载并关机。

```powershell
# 1. 写提示词到 tmp/prompt.txt（UTF-8）
#    建议写明：画面内容与运动、画幅、时长、清晰度

# 2. 生成（示例：16:9 / 10 秒 / 0.98MP）
.\scripts\h3.ps1 cloud generate --config config\minimax-h3-cloud\config.json --aspect-ratio 16:9 --duration-seconds 10 --megapixels 0.98 --prompt-file tmp\prompt.txt --output-dir outputs

# 3. 查看状态（应为 stopped）
.\scripts\h3.ps1 cloud status --config config\minimax-h3-cloud\config.json
```

其他常用命令：

```powershell
.\scripts\h3.ps1 cloud status --config config\minimax-h3-cloud\config.json   # 查看实例状态
.\scripts\h3.ps1 cloud start --config config\minimax-h3-cloud\config.json    # 仅开机
.\scripts\h3.ps1 cloud stop --config config\minimax-h3-cloud\config.json --yes # 关机
.\scripts\h3.ps1 provision plan                                              # 只读查看库存与实时价格
.\scripts\h3.ps1 cloud generate --help                                       # 全部生成参数（首帧/尾帧/参考图）
```

支持模式：文生视频、首帧生视频、尾帧生视频、首尾帧生视频、参考图生视频（1–9 张）。
输出位置：`data/minimax-h3-cloud/outputs/<任务ID>/`。

## 注意事项

- 实例按量计费约 ¥3.15–3.37/小时；`generate` 默认任务结束立即关机，并设置 30 分钟兜底关机。
- 本项目的付费生成任务禁止使用 `--keep-running`，每任务自动关机。
- `config/` 下含密钥文件，请勿上传、提交或发送给他人。
- 项目内所有命令通过 `scripts/env.ps1`（或 `scripts/env.sh`）设置环境变量，把配置/数据/状态重定向到本项目。

## 白手套 V2：Ink V3 动态字效重制

V2 底片与旧成片保留不动。新一版程序 GPU 透明字效采用书法字形、逐句关键词异字体/异色/放大、墨迹扩散/侵蚀、片边雾、擦痕、灰烬与桥段脉冲，并以新文件名合成，不覆盖旧版本。操作说明、字体许可和视觉参考见 [`docs/film-v2-ink-overlay.md`](docs/film-v2-ink-overlay.md)。
