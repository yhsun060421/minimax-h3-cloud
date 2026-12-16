# MiniMax H3 云端视频生成项目 · 强制执行规则

本文件与本项目记忆（`~/.claude/projects/D--HuaweiMoveData-Users-Cabbage-Desktop-minimax-h3/memory/`）
中的规则对**每一步操作**生效，所有 Agent 必须遵循。

## 1. 本地调度 Agent

- 使用 orca 中配置的 **deepseekv4.1Flash1214**（本地多 Agent 架构）调度优云智算平台的云算力。
- **不使用 Codex**，不安装、不调用 Codex CLI / Codex 插件。
- 直接调用本目录 `vendor/MiniMax-H3-Cloud/plugins/minimax-h3-cloud/runtime` 下的 Node 编排脚本。

## 2. 目录规划（所有配置必须在项目文件夹内完成）

项目根目录：`D:\HuaweiMoveData\Users\Cabbage\Desktop\minimax-h3`

| 路径 | 用途 | 归属 |
|---|---|---|
| `MiniMax-H3-本地多Agent视频生成方案.pdf` | 交付物：方案 PDF | 项目文件 |
| `vendor/MiniMax-H3-Cloud/` | 上游插件源码（只读为主，不随意改动） | 项目文件 |
| `vendor/MiniMax-H3-Prompt-Rewriter/` | **提示词重写器源码**（pytraveler/MiniMax-H3-Prompt-Rewriter-ComfyUI，MIT，v0.38.0） | 项目文件 |
| `.venv/` | 项目内 Python 虚拟环境（CompShare CLI + 提示词重写器 API 依赖） | 项目文件 |
| `config/compshare/config.json` | 优云智算 API 凭证（**含密钥，禁止打印/外传**） | 配置 |
| `config/minimax-h3-cloud/config.json` | 插件配置（5090-64GB、实例 ID 等） | 配置 |
| `config/comfyui-user/minimax_h3_rewriter/api_profiles.json` | 提示词重写器 API Provider 配置（无明文密钥） | 配置 |
| `config/comfyui-user/minimax_h3_rewriter/guides/` | 官方 H3 写作指南（base_en / ref_en） | 配置 |
| `data/minimax-h3-cloud/outputs/` | 生成的视频与任务 manifest | 输出 |
| `data/prompt-rewriter/` | 提示词重写产物（prompt.txt / sections.json / findings.txt / report.json） | 输出 |
| `state/minimax-h3-cloud/` | 运行时状态 | 状态 |
| `logs/` | 操作日志 | 日志 |
| `vendor/Toonflow-app/` | Toonflow AI 短剧画布源码与构建产物（Web + Server，Bun 本地运行，已忽略提交） | 项目文件 |
| `data/toonflow/` | Toonflow 数据目录（`TOONFLOW_DATA_DIR`）：工作区 `workspaces/`、自定义 Provider `providers/h3yun.ts` | 数据/配置 |
| `data/h3-bridge/` | 本地 H3 桥接任务目录（prompt、h3-cloud 日志、生成 MP4） | 运行时数据 |
| `scripts/h3_bridge.mjs` | 本地 H3 桥接服务（127.0.0.1:18900），把 Toonflow 生成请求转给 `h3-cloud.mjs` | 项目文件 |
| `scripts/start-web-stack.ps1` / `stop-web-stack.ps1` / `status-web-stack.ps1` | 一键启动/停止/检查 Toonflow + h3-bridge | 项目文件 |
| `docs/队友使用指南-Toonflow画布.md` | 给队友的 Tailscale 安装与画布访问说明 | 文档 |
| `scripts/` | 本地封装脚本（环境变量重定向、h3 入口、`h3_prompt.py` 提示词重写器 CLI、`h3-prompt.ps1`/`h3-prompt.sh`） | 项目文件 |
| `scripts/comfy_shim/folder_paths.py` | 无 ComfyUI 环境的路径兼容层，把配置/指南指向本项目 | 项目文件 |
| `docs/prompt-rewriter.md` | 提示词重写器部署与使用说明 | 文档 |
| `outputs/` | 最终导出视频（如需统一归档） | 输出 |
| `tmp/` | 临时文件（可随时清空，不得放配置或交付物） | 临时文件 |

**规则：**

- 所有配置、缓存、临时文件一律放进上述项目目录，不写到用户主目录或 `%APPDATA%`。
  - `COMPSHARE_CONFIG_FILE` 指向 `config/compshare/config.json`
  - `XDG_CONFIG_HOME` 指向 `config/`
  - `XDG_DATA_HOME` 指向 `data/`
  - `XDG_STATE_HOME` 指向 `state/`
  - 统一通过 `scripts/env.ps1` / `scripts/env.sh` 或 `scripts/h3.ps1` 注入。
- 临时文件只放 `tmp/`，任务完成或中断后清理；配置文件与交付物不得放入 `tmp/`。
- 不得在项目目录之外创建项目文件、修改全局环境或安装全局包。
- 不得打印、回显、复制 API Key / Secret 到对话、日志或提交记录。

## 3. 云端资源使用纪律（优云智算）

- 固定配置：**5090-64GB**（RTX 5090 32GB / 14 核 / 64GB 内存 / 100GB 云盘，实测约 ¥3.64–3.87/小时）。
  说明：原方案推荐的 5090-96GB 在优云智算所有可用区均无库存，经用户确认改用插件自带的 5090-64GB 候选配置，
  最高价校验已在 `official-comfyui-033-5090-64gb-turbo-candidate.json` 中调整为 ¥4.0/小时。
- 启动任何付费资源前：先 `h3-provision plan` 查看实时库存与价格，并确认账户余额。
- 创建实例必须带 `--yes` 且设置 30 分钟兜底关机（插件自动完成）。
- 生成使用 `h3-cloud generate`（默认任务结束立即关机）；任务完成后必须 `h3-cloud status` 确认状态为 `stopped`。
- 不得使用 `--keep-running`，除非用户明确要求保留实例。
- 用户账户余额有限（约 ¥10）：先跑通流程，任务结束立刻关机，不重复提交付费任务。
- 已有 `prompt_id` 的失败任务只能恢复原任务，不得重复提交。

## 4. 工作流程

1. 用 `scripts/h3.ps1 status`（或 node 直接调用）检查实例状态。
2. 生成视频：`scripts/h3.ps1 generate --aspect-ratio 16:9 --duration-seconds <2-15> --megapixels <0.2-1.0> --prompt-file tmp/prompt.txt`。
   - 实例 ID：`cpod-1yygm8s7z9o4`（已关机，保存在 `config/minimax-h3-cloud/config.json`）。
   - 注意：优云 5090 库存紧张，开机时可能遇到 `RetCode 226604 out of resources`，需要等库存恢复后重试；
     不要新建替代规格，除非用户明确同意。
   - 优云镜像已启用 ComfyUI Bearer 鉴权，插件已通过 `provider.getComfyToken()` 自动读取 `JUPYTER_TOKEN`，无需手工干预。
3. 生成结束检查 `status` 为 `stopped`，用 `ffprobe` 验证输出 MP4，并把成片路径报告给用户。
4. 对上游插件的本地补丁见 `docs/patches.md`，改动需同步提交到 GitHub 仓库。

## 5. 提示词重写器（普通提示词/剧本 → MiniMax H3 官方格式）

**何时使用：** 队友提供的剧本、分镜或普通提示词在提交云端 MiniMax H3 生成之前，必须先用本项目转换为
H3 官方结构化提示词（T2VA / I2VA / FL2VA / L2VA 的 `integrated_multimodal_description` 等三字段，
或 Ref2VA 的六段格式），并用它检查字段、镜头、时长、标签是否合规；也可以用它校验手工写好的提示词。
不要把未经整理的普通散文直接丢给 H3（极简测试除外）。

**项目路径与版本：**
- 上游源码：`vendor/MiniMax-H3-Prompt-Rewriter/`（`pytraveler/MiniMax-H3-Prompt-Rewriter-ComfyUI`，MIT，v0.38.0，commit `e7a1a85`）
- 本地 CLI：`scripts/h3_prompt.py`；封装入口：`scripts/h3-prompt.ps1`（PowerShell）/ `scripts/h3-prompt.sh`（Git Bash）
- 路径兼容层：`scripts/comfy_shim/folder_paths.py`（无完整 ComfyUI 时把文件引导到本项目内）
- API Provider 配置：`config/comfyui-user/minimax_h3_rewriter/api_profiles.json`
  - `deepseek`：`https://api.deepseek.com`，模型 `deepseek-flash`，凭证只从环境变量 `DEEPSEEK_API_KEY` 读取（不要写入文件/日志）。
  - `llama-server-local`：`http://127.0.0.1:8080/v1`（匿名，本地调试）。
- 官方写作指南：`config/comfyui-user/minimax_h3_rewriter/guides/VIDEO_PROMPT_WRITING_GUIDE_base_en.md` 与 `..._ref_en.md`
- 输出目录：`data/prompt-rewriter/<时间>-<task>/`（`prompt.txt`、`sections.json`、`findings.txt`、`report.json`、`request.json`）
- 详细说明：`docs/prompt-rewriter.md`

**常用命令（在项目根目录，先加载 `scripts/env.ps1` / `env.sh`）：**
```powershell
# 不调用 API：生成官方 guide 的 system/user prompt，交给本地 deepseekv4.1Flash1214（orca）去写
.\scripts\h3-prompt.ps1 build --prompt-file tmp\draft.txt --task T2VA --duration 10 --aspect-ratio 16:9

# 调用 DeepSeek API 自动重写（需先设置 $env:DEEPSEEK_API_KEY）
.\scripts\h3-prompt.ps1 rewrite --prompt-file tmp\draft.txt --task T2VA --duration 10 --aspect-ratio 16:9 --profile deepseek

# 校验已有提示词
.\scripts\h3-prompt.ps1 check --prompt-file data\prompt-rewriter\xxx\prompt.txt --task T2VA --duration 10

# 查看 provider / 下载指南
.\scripts\h3-prompt.ps1 profiles
.\scripts\h3-prompt.ps1 guides
```

**规则：**
- 仍由本地 orca 的 deepseekv4.1Flash1214 作为调度 Agent，不使用 Codex。
- `--task` 必须与后续云端生成模式一致：T2VA→文生视频；I2VA→`--first-frame-image`；L2VA→`--last-frame-image`；
  FL2VA→首帧+尾帧；Ref2VA→`--reference-image`（1–9 张）。参考素材元数据用 `--references-json` 提供，
  每个引用需要 `description`（格式见 `docs/prompt-rewriter.md`）。
- 重写后的 `prompt.txt` 直接传给 `.\scripts\h3.ps1 cloud generate --prompt-file <prompt.txt> ...`；
  注意 5090-64GB 候选配置不跑 15 秒 0.9MP 及以上组合，任务结束必须保持自动关机。
- 只部署了 API/Guide 所需依赖到 `.venv`（requests/aiohttp/certifi/cryptography）；本地 LoRA/GGUF 权重路径未安装，
  当前工作区也没有 ComfyUI 节点环境；不要在没有确认的情况下安装全量依赖或下载几十 GB 模型。
- 不得提交 `config/comfyui-user/minimax_h3_rewriter/api_secrets.enc`、SSH 缓存或任何 API Key；`api_profiles.json` 中只保存环境变量名。

## 6. Toonflow 局域网/团队画布（总服务器部署）

**角色分工：** 本机（家里的总服务器）只负责 **Toonflow 网站 + h3-bridge 本地桥接**，不在本机跑 MiniMax H3 模型。真正生成视频时，
由 `scripts/h3_bridge.mjs` 调用现有 `h3-cloud.mjs`，临时启动优云 5090、生成完成后自动关机；云端关机时网站依然可以打开，
只是点击生成时才会按需启动云端算力。

**路径与入口：**
- 源码/构建：`vendor/Toonflow-app/`（HBAI-Ltd/Toonflow-app，MIT，commit `4c38a988`，Bun 1.4.2 本地运行，`build/server` + `build/web`）
- 数据目录：`data/toonflow/`（`TOONFLOW_DATA_DIR`）；团队项目画布保存在 `data/toonflow/workspaces/`
- 自定义媒体 Provider：`data/toonflow/providers/h3yun.ts`（id `h3yun`，模型 `MiniMax-H3-Turbo`，显示为“MiniMax H3 Turbo（优云 5090）”）
- 本地桥接服务：`scripts/h3_bridge.mjs`（默认监听 `127.0.0.1:18900`，任务目录 `data/h3-bridge/jobs/`）
- 启停脚本：`.\scripts\start-web-stack.ps1`、`.\scripts\stop-web-stack.ps1`、`.\scripts\status-web-stack.ps1`
- 对外地址：`http://100.108.46.6:3000`（Tailscale 节点 `cabbage`，tailnet `taild84d04.ts.net`；备用 `http://cabbage.taild84d04.ts.net:3000`）
- 队友文档：`docs/队友使用指南-Toonflow画布.md`

**规则：**
- Toonflow 页面与 API **没有独立登录鉴权**，只能通过 Tailscale 内网访问；禁止把 3000 端口暴露到公网或使用 Funnel；Tailscale ACL/账号即门禁。
- 任何视频生成必须通过 `h3yun.ts` → `h3_bridge.mjs` → `h3-cloud.mjs`，使用优云 5090-64GB 实例；不得改成本地跑模型或绕过自动关机。
- 生成任务结束后必须确认 `h3-cloud.mjs status` 为 `stopped`，不要让云端实例空转。
- `scripts/h3_bridge.mjs` 串行执行云端任务（单 GPU 排队），一次只跑一个 h3-cloud 生成。
- Toonflow 数据/构建产物很大，`vendor/Toonflow-app/`、`data/`、`logs/`、`state/` 不入库；仓库只保留脚本、配置样例、文档与提示词重写器补丁。
- 重启总服务器后执行 `.\scripts\start-web-stack.ps1` 即可恢复网站与桥接服务。
