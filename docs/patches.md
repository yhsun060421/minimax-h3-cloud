# 对上游 MiniMax-H3-Cloud 的本地补丁说明

上游仓库：https://github.com/Sac-Y/MiniMax-H3-Cloud （`vendor/MiniMax-H3-Cloud/`）

为适配 Windows 本地调度与优云智算最新 ComfyUI 镜像，做了以下 3 处补丁：

## 1. 修复远程命令二次加引号（Windows 下必现）

文件：`plugins/minimax-h3-cloud/runtime/src/providers/compshare-provider.mjs` 的 `runRemoteCommand`

- 现象：`remote_exit_nonzero`，远端报 `bash: line 1: 'printf' 'READY': command not found`。
- 原因：插件先用 `remoteShellCommand()` 把命令拼成一个带单引号的字符串，再传给 `compshare instance ssh --`，
  而 CompShare CLI 会对 `--` 后的参数再做一次 `shlex.join`，形成二次引用；Windows 下 SSH 直接透传后
  远端把整串当作一个命令名。
- 修复：直接把命令参数数组展开传入（`...command`），由 CompShare CLI 统一做一次 `shlex.join`。

## 2. 适配优云 ComfyUI 基础镜像 0.33.0 的 Bearer 鉴权

文件：`src/comfy-client.mjs`、`scripts/h3-cloud.mjs`、`scripts/h3-comfy.mjs`、`src/providers/compshare-provider.mjs`

- 现象：ComfyUI `/system_stats` 返回 `HTTP 401 {"error": "unauthorized"}`。
- 原因：镜像内的 `comfy_auth.py` 对 HTTP/WebSocket 启用了实例级鉴权，
  要求 `Authorization: Bearer <JUPYTER_TOKEN>`（token 来自容器环境变量）。
- 修复：
  - `ComfyClient` 支持可选 token，所有 `request()` 与 `download()` 自动带 Bearer 头；
  - `h3-cloud.mjs` 在打开 SSH 隧道后调用 `provider.getComfyToken()` 获取 token，
    并通过环境变量 `H3_COMFY_AUTH_TOKEN` 传给 `h3-comfy.mjs`；
  - `getComfyToken()` 优先读 `$JUPYTER_TOKEN`，SSH 会话中没有时回退读取 `/proc/1/environ`。
  - 不修改镜像鉴权、不关闭安全认证。

## 3. 5090-64GB 候选配置最高价上限 2.6 → 4.0 元/小时

文件：`deployments/compshare/official-comfyui-033-5090-64gb-turbo-candidate.json`

- 原因：原方案推荐的 5090-96GB 在优云智算所有可用区无库存，经用户确认改用插件自带的 5090-64GB 候选配置；
  查询时实时价格为 ¥3.87/小时（超过原上限 ¥2.6，会被价格守卫拒绝）。
- 用户确认后将 `maximumHourlyPrice` 调整为 4.0；实例实际账单约 ¥3.64/小时 + 磁盘 ¥0.02/小时。


## 4. 满血版 MiniMax H3 BF16 原生 20-step 运行配置（2026-12-17）

用户要求改用更高算力实例（≥ ¥8/小时）并部署满血版 MiniMax H3、常开不反复开关机后新增以下**新增文件**（未改动原有 Turbo 8-step 配置）：

- 新工作流：`workflows/official-h3-fl2va-native-20step-bf16-api.json`
  - 使用 `minimax_h3_fl2va_bf16.safetensors`（原版未剪枝 BF16，66.3GB）+ `qwen3vl_32b_minimax_h3_bf16.safetensors`（51.5GB）
  - 移除 Turbo 8-step LoRA，`BasicScheduler` 改为原生 **20 步**（`simple`、`res_multistep`）
- 新 Runtime Spec：`runtime-specs/minimax-h3-full-bf16-native20step-comfyui-033-v1.json`
  - 模型 SHA-256 来自 ModelScope 仓库元数据并与本地缓存大小核对
- 新 Profile：`profiles/compshare-official-h3-full-bf16-native20step-033-rtx6000d.json`
- 新 Deployment Binding：`deployments/compshare/official-comfyui-033-rtx6000d-full-bf16.json`
  - 镜像：`compshareImage-1u5sggbztpy6`（ComfyUI 基础镜像纯净版 0.33.0 通用版）
  - 规格：`RTX6000D` × 1 / 20 核 / 120GiB 内存 / 100GiB 云盘；实际实例硬件为 **NVIDIA RTX PRO 6000 Blackwell Server Edition 97887 MiB**，按 RTX6000D 计费约 ¥8.05/小时 + 磁盘 ¥0.04/小时（实测约 ¥8.09–8.52/小时）。
- 新实例：`cpod-1z02t73seeh8`（`minimax-h3-full-rtx6000d`，cn-sh2-03）
- 常开设置（用户明确要求）：`config/minimax-h3-cloud/config.json` 中 `safety.stopAfterJob=false`、`safety.scheduleStopAfter=null`，`film_v2_core.invoke_h3` 传入 `--keep-running`，不再每次任务后关机；旧的 5090 实例 `cpod-1yygm8s7z9o4` 已停止。
