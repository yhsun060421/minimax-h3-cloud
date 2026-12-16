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
| `.venv/` | 项目内 Python 虚拟环境（CompShare CLI） | 项目文件 |
| `config/compshare/config.json` | 优云智算 API 凭证（**含密钥，禁止打印/外传**） | 配置 |
| `config/minimax-h3-cloud/config.json` | 插件配置（5090-96GB、实例 ID 等） | 配置 |
| `data/minimax-h3-cloud/outputs/` | 生成的视频与任务 manifest | 输出 |
| `state/minimax-h3-cloud/` | 运行时状态 | 状态 |
| `logs/` | 操作日志 | 日志 |
| `scripts/` | 本地封装脚本（环境变量重定向、h3 入口） | 项目文件 |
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
