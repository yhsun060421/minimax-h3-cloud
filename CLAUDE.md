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
| `vendor/DazhiApp/` | **大智创作平台解包应用**（本地 Web 化，来源：`大智创作平台-0.1.0-安装包.exe`；体积大，gitignore） | 项目文件 |
| `config/dazhi/film-agent.config.json` | 大智 film-agent 配置（端口 8191、数据目录、技能目录） | 配置 |
| `data/dazhi/data/` | 大智项目库、任务记录、画布媒体、云视频配置（含密钥，gitignore） | 数据 |
| `data/h3-minimax-bridge/jobs/` | 大智云视频桥接任务目录与成片 | 输出 |
| `scripts/dazhi_proxy.mjs` | Tailscale 网页反代（0.0.0.0:3000 → 127.0.0.1:8191）与低安全上下文 polyfill | 项目文件 |
| `scripts/h3_minimax_bridge.mjs` | 大智 MiniMax Video-V2 协议桥（127.0.0.1:18900 → `h3-cloud.mjs generate`） | 项目文件 |
| `scripts/start-dazhi-stack.ps1` / `stop-dazhi-stack.ps1` / `status-dazhi-stack.ps1` | 大智 Web 栈启停与状态 | 项目文件 |
| `docs/dazhi-web.md` | 大智 Web 化架构、端口、补丁清单、测试记录与排障 | 文档 |
| `docs/队友使用指南-大智画布.md` | 队友 Tailscale 安装与画布访问说明 | 文档 |
| `.venv/` | 项目内 Python 虚拟环境（CompShare CLI + 提示词重写器 API 依赖） | 项目文件 |
| `config/compshare/config.json` | 优云智算 API 凭证（**含密钥，禁止打印/外传**） | 配置 |
| `config/minimax-h3-cloud/config.json` | 插件配置（5090-64GB、实例 ID 等） | 配置 |
| `config/comfyui-user/minimax_h3_rewriter/api_profiles.json` | 提示词重写器 API Provider 配置（无明文密钥） | 配置 |
| `config/comfyui-user/minimax_h3_rewriter/guides/` | 官方 H3 写作指南（base_en / ref_en） | 配置 |
| `data/minimax-h3-cloud/outputs/` | 生成的视频与任务 manifest | 输出 |
| `data/prompt-rewriter/` | 提示词重写产物（prompt.txt / sections.json / findings.txt / report.json） | 输出 |
| `state/minimax-h3-cloud/` | 运行时状态 | 状态 |
| `logs/` | 操作日志 | 日志 |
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

## 6. 大智创作平台（网页化 + 云视频 + 无限画布）

**授权范围：** 依据项目根目录《大智创作平台-著作权授权书》（刘大智授权孙毅恒，2026-12-16），
仅限**非商业教学 / 课堂 / 学习研究**：可反编译、调试、打补丁、去除授权校验、二次开发、
部署到本机及 Tailscale 内网网页，并接入 MiniMax H3。授权书原件禁止提交 GitHub。

**何时使用：** 需要把大智平台作为多人可见的无限画布，并通过画布/云视频面板调用优云 MiniMax H3 时。
网页服务只负责界面与编排，模型算力仍在优云；云端关机时网站与已有画布仍可打开。

**路径与入口：**
- 服务：`film-agent`（127.0.0.1:8191）、`comfyui-gateway`（127.0.0.1:8190）、
  `dazhi-proxy`（0.0.0.0:3000）、`h3-minimax-bridge`（127.0.0.1:18900，调用 `h3-cloud.mjs generate`）。
- 访问：`http://100.108.46.6:3000/app/workspace?mode=canvas`（Tailscale 内网；本机/队友说明见 `docs/队友使用指南-大智画布.md`）。
- 项目「MiniMax H3 短剧画布」：`058ec7ff-61d3-417f-abab-1a808f978c23`；
  创作空间：`a86574f2-c829-4a15-8c67-56f5bfd0ec03`；画布：`AhlAdVNvICph3SKi5ovyR`。
- 详细补丁、配置与排障见 `docs/dazhi-web.md`；上游大智解包与安装包已 gitignore，不能提交大体积文件与授权书。

**启停命令：**
```powershell
powershell -ExecutionPolicy Bypass -File scripts\start-dazhi-stack.ps1    # 启动（WMI 常驻）
powershell -ExecutionPolicy Bypass -File scripts\status-dazhi-stack.ps1   # 端口/进程/云实例状态
powershell -ExecutionPolicy Bypass -File scripts\stop-dazhi-stack.ps1     # 停止本地 Web 栈
```

**规则：**
- 大智云视频配置的 Base URL 为 `http://127.0.0.1:18900`（本地桥接），模型 `MiniMax-H3`；
  生成必须经桥接调用 `h3-cloud.mjs generate`，结束后确认优云实例 `stopped`，不得长时间空转。
- 修改 `vendor/DazhiApp/` 的补丁必须同步记录到 `docs/dazhi-web.md` 第 5 节。
- 画布节点保存在浏览器本地 IndexedDB；服务端保存项目绑定、画布媒体与任务记录。
- 代理绕过必须包含 `100.*;*.ts.net;cabbage`，否则浏览器访问 Tailscale 地址会 502。

## 7. Skill 驱动影视长视频流水线（剧本 + 人物建模图 → 4K 关键帧 → H3 多段 → 画布）

**何时使用：** 用户提供剧本文件 + 人物建模图片，需要先做剧本/镜头分析、生成首尾关键帧、
构建 MiniMax H3 提示词、生成超过 15 秒的长视频并放回画布时。

**顺序（必须按此顺序，不得跳过 skill）：**
1. **先走 skill**：`vendor/AI-Film-Skills/文娱岛_AI影视Skills_学生分享包_20261209/skills/`
   - `ai-film-router` 入口与阶段路由；
   - `h3-script-video-prompter` 剧本 → 5–15 秒独立分段、气闸缓冲、双视角审核；
   - `h3-prompt-writing` 官方三段式/六段式规范；
   - `deepwhite-director-shooting-v3-7` / `director-laozhi` 景别、轴线、镜头与表演；
   - `neoimage-prompt-engine` 参考图分工与建图提示词。
2. **4K 首尾关键帧**：`scripts/hualong_image.py` / `film_pipeline.py keyframes`，火龙
   `https://api.hualong-ai.com` 的 GPT-Image-2.6，显式 `4096x2304`（16:9 4K），人物建模图作为
   `/v1/images/edits` 参考图保持身份；每段生成 `first`/`last` 两张用于衔接与 FL2VA。
3. **H3 提示词构建**：用 `h3-script-video-prompter`/`h3-prompt-writing` 规则或 `scripts/h3_prompt.py`，
   输出三段式字段（integrated_multimodal_description / overall_soundscape / non_diegetic_music），
   Speaker ID 全片固定，中文台词放 `<d>[Chinese] ...</d>`。
4. **云端生成**：`scripts/film_pipeline.py videos` 逐段调用 `h3-cloud.mjs generate
   --first-frame-image --last-frame-image`，每段 2–15 秒，自动开机/下载/关机；结束后必须确认实例 `stopped`。
5. **拼接与画布**：`scripts/film_pipeline.py assemble` 用 ffmpeg 拼接并输出 4K 成片；
   关键帧、分段视频、最终成片上传画布媒体并在画布新增节点。
6. **硬约束**：分段只能落在剧本镜头硬切点，**不得把单一镜头拆分到两个视频片段**；
   若必须拆分同一连续镜头，后段首帧必须直接复用前段尾帧同一张关键帧（同文件/同 URL）；
   每段 H3 原生音频必须保留并在拼接后校验音轨，不得静音成片。

**安全规则：**
- GitHub 仓库必须保持 **Private**；火龙 API 凭证只存 `config/hualong/config.json`，该目录已 gitignore，
  不得打印、回显、提交或写入日志/文档。
- 技能包 `vendor/AI-Film-Skills/`、原始素材 `恐怖片素材/`、压缩包与 `data/` 均不提交 GitHub。
- 完整说明：`docs/film-production-pipeline.md`；当前项目：`data/film-projects/white-gloves/project.json`。

