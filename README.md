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
│   └── 队友使用指南-Toonflow画布.md  # 队友 Tailscale 安装与画布访问说明
├── vendor/Toonflow-app/         # Toonflow AI 短剧画布（本地部署，不入库）
├── data/toonflow/               # Toonflow 数据目录（workspaces / providers/h3yun.ts）
├── data/h3-bridge/              # H3 桥接任务目录（prompt / h3-cloud 日志 / 成片）
├── scripts/h3_bridge.mjs        # Toonflow → h3-cloud.mjs 本地桥接服务（127.0.0.1:18900）
├── scripts/start-web-stack.ps1  # 一键启动 Toonflow + h3-bridge（stop/status 同名脚本）
├── config/comfyui-user/minimax_h3_rewriter/  # 提示词重写器 provider 配置与官方写作指南
├── logs/                        # 操作日志
├── outputs/                     # 成片归档（可选）
├── scripts/
│   ├── env.ps1 / env.sh         # 把全部配置重定向到本项目目录
│   ├── h3.ps1 / h3.sh           # 插件入口封装（onboard / provision / cloud）
│   ├── h3_prompt.py             # 提示词重写器本地 CLI（profiles / guides / build / rewrite / check）
│   ├── h3-prompt.ps1 / .sh      # 提示词重写器封装入口
│   └── comfy_shim/folder_paths.py  # 无 ComfyUI 的路径兼容层
├── tmp/                         # 临时文件（可随时清空）
└── vendor/
    ├── MiniMax-H3-Cloud/        # 上游云端生成插件源码
    └── MiniMax-H3-Prompt-Rewriter/  # 提示词重写器源码（MIT，v0.38.0）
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

## 团队画布（Toonflow + Tailscale）

- Toonflow 画布运行在本机（总服务器只负责网站），访问地址：`http://100.108.46.6:3000`（Tailscale 节点 `cabbage`）。
- 模型不跑在本机：画布视频节点 → `data/toonflow/providers/h3yun.ts` → `scripts/h3_bridge.mjs`（127.0.0.1:18900）→ `h3-cloud.mjs` → 优云 5090（按任务开机、完成后自动关机）。
- 启停：
  ```powershell
  .\scripts\start-web-stack.ps1    # 启动 Toonflow:3000 + h3-bridge:18900
  .\scripts\status-web-stack.ps1   # 检查网站、桥接与优云实例状态
  .\scripts\stop-web-stack.ps1     # 停止本地网站与桥接
  ```
- 队友使用说明见 `docs/队友使用指南-Toonflow画布.md`。

## 已完成配置

- [x] CompShare CLI 安装于 `.venv`（`compshare.exe` 0.5.11）
- [x] 优云智算凭证写入 `config/compshare/config.json`（profile：`minimax-h3`）
- [x] 插件配置写入 `config/minimax-h3-cloud/config.json`（资源：`5090-64gb`）
- [x] 5090-64GB 实例创建并完成 MiniMax H3 Runtime 部署验证（实例 ID：`cpod-1yygm8s7z9o4`）
- [x] 端到端跑通：文生视频 · 16:9 · 2 秒 · 0.2MP → 成片已下载（`data/minimax-h3-cloud/outputs/h3-20261216052701-66f4327b/`）
- [x] 实例已关机，按量计费停止；状态 `stopped`，可随时充值后直接生成
- [x] 已适配优云 ComfyUI 0.33.0 镜像的 Bearer 鉴权与 Windows 远程命令（见 `docs/patches.md`）

## 日常使用（充值后直接生成）

> 优云智算余额不足时，先在 https://console.compshare.cn/ 充值。
> 只要账户有余额，执行下面任一命令即可：脚本会自动开机、准备 Runtime、生成、下载并关机。

```powershell
# 1. 写提示词到 tmp/prompt.txt（UTF-8）
#    建议写明：画面内容与运动、画幅、时长、清晰度

# 2. 生成（示例：16:9 / 10 秒 / 0.98MP）
.\scripts\h3.ps1 generate --aspect-ratio 16:9 --duration-seconds 10 --megapixels 0.98 --prompt-file tmp\prompt.txt

# 3. 查看状态（应为 stopped）
.\scripts\h3.ps1 status
```

其他常用命令：

```powershell
.\scripts\h3.ps1 status                         # 查看实例状态
.\scripts\h3.ps1 start                          # 仅开机
.\scripts\h3.ps1 stop --yes                     # 关机
.\scripts\h3.ps1 provision plan                 # 只读查看库存与实时价格
.\scripts\h3.ps1 generate --help                # 全部生成参数（首帧/尾帧/参考图）
```

支持模式：文生视频、首帧生视频、尾帧生视频、首尾帧生视频、参考图生视频（1–9 张）。
输出位置：`data/minimax-h3-cloud/outputs/<任务ID>/`。

## 注意事项

- 实例按量计费约 ¥3.15–3.37/小时；`generate` 默认任务结束立即关机，并设置 30 分钟兜底关机。
- 不要使用 `--keep-running`，除非确实需要保持实例运行。
- `config/` 下含密钥文件，请勿上传、提交或发送给他人。
- 项目内所有命令通过 `scripts/env.ps1`（或 `scripts/env.sh`）设置环境变量，把配置/数据/状态重定向到本项目。
