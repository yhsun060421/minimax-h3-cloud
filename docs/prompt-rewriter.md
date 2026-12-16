# MiniMax H3 提示词重写器（本地部署）

上游项目：[pytraveler/MiniMax-H3-Prompt-Rewriter-ComfyUI](https://github.com/pytraveler/MiniMax-H3-Prompt-Rewriter-ComfyUI)
（MIT License，v0.38.0，commit `e7a1a85`，已克隆到 `vendor/MiniMax-H3-Prompt-Rewriter/`）

它把普通的剧本/分镜/一句话提示词，按照 MiniMax 官方写作指南（`h3-prompt-writing`）
转换为 MiniMax H3 官方结构提示词（Base 或 Ref2VA 六段格式）。

## 为什么不用完整 ComfyUI？

原项目是 ComfyUI 节点包。当前工作区没有安装 ComfyUI，因此本部署只启用它的
**纯 Python 核心模块（API Writer / Guide Prompt / Prompt Check）**：

- 依赖已安装到项目 `.venv`：`requests`、`aiohttp`、`certifi`、`cryptography`；
- `scripts/comfy_shim/folder_paths.py` 让项目的配置文件、指南文件落在本项目目录内；
- `scripts/h3_prompt.py` 直接调用上游的 `api_text / api_client / guide_prompt / checks` 模块；
- 本地 LoRA / GGUF 权重路径未安装（需要 transformers/peft/accelerate/bitsandbytes 与 Qwen 模型），
  当前使用 OpenAI 兼容 API（DeepSeek）或本地 Agent build 模式。

## 目录与文件

| 路径 | 说明 |
|---|---|
| `vendor/MiniMax-H3-Prompt-Rewriter/` | 上游项目源码（MIT，已移除嵌套 `.git`） |
| `scripts/h3_prompt.py` | 本地命令行入口（profiles / guides / build / rewrite / check） |
| `scripts/h3-prompt.ps1` / `h3-prompt.sh` | 自动加载 `env.ps1` / `env.sh` 的封装 |
| `scripts/comfy_shim/folder_paths.py` | 无 ComfyUI 环境的路径兼容层 |
| `config/comfyui-user/minimax_h3_rewriter/api_profiles.json` | API Provider 配置 |
| `config/comfyui-user/minimax_h3_rewriter/guides/` | 官方写作指南 base_en / ref_en |
| `data/prompt-rewriter/<时间>-<task>/` | 重写结果（prompt.txt、sections.json、findings.txt、report.json、request.json） |

## Provider 配置

`api_profiles.json` 中已配置：

- `deepseek`：`https://api.deepseek.com`，模型 `deepseek-flash`，凭证来自环境变量
  `DEEPSEEK_API_KEY`（不落盘、不提交）。
- `llama-server-local`：`http://127.0.0.1:8080/v1`，匿名，本地调试/测试用。

设置 DeepSeek Key（当前终端有效）：

```powershell
$env:DEEPSEEK_API_KEY = "sk-..."
.\scripts\h3-prompt.ps1 profiles
```

也可以修改 `api_profiles.json` 中的 `model` / `base_url` / 增加其它 OpenAI 兼容 provider；
密钥只用环境变量（`secret.kind = "environment"`）或上游加密 vault（需要 ComfyUI 的 `api_admin key-set`）。

## 命令

### 1. 查看/下载指南

```powershell
.\scripts\h3-prompt.ps1 profiles
.\scripts\h3-prompt.ps1 guides
```

### 2. build：不调用 API，生成本地 Agent 用的 system/user prompt

适用于没有 DeepSeek API Key，或想让本地 orca 的 deepseekv4.1Flash1214 来重写的场景：

```powershell
.\scripts\h3-prompt.ps1 build `
  --prompt-file tmp\draft.txt `
  --task T2VA --duration 10 --aspect-ratio 16:9
```

产物在 `data/prompt-rewriter/<时间>-T2VA/`（或用 `--output-dir` 指定）：
`system_prompt.txt`（含官方完整指南与输出合同）、`user_prompt.txt`、`request.json`。
把 `system_prompt.txt` + `user_prompt.txt` 交给本地 DeepSeek Agent，即可得到官方格式提示词。

### 3. rewrite：调用已配置的 LLM API 自动重写

```powershell
.\scripts\h3-prompt.ps1 rewrite `
  --prompt-file tmp\draft.txt `
  --task T2VA --duration 10 --aspect-ratio 16:9 `
  --profile deepseek
```

可选 `--repair-once`（最多一次额外修复请求）、`--max-tokens`、`--temperature`、
`--response-format text|json_object|json_schema`、`--timeout-seconds`。

### 4. check：检查已有提示词

```powershell
.\scripts\h3-prompt.ps1 check --prompt-file data\prompt-rewriter\xxx\prompt.txt --task T2VA --duration 10
```

### 5. 参考素材（I2VA / FL2VA / L2VA / Ref2VA）

用 `--references-json` 传 JSON 数组（文件路径或直接 JSON 字符串）：

```json
[
  {"slot": "ref_0", "role": "Picture", "kind": "image", "description": "首帧：雨夜车站，女孩站在灯下"},
  {"slot": "ref_1", "role": "Subject", "kind": "image", "description": "女孩：短发，蓝色外套"}
]
```

- `T2VA`：忽略 references；
- `I2VA`：1 个 `Picture`；
- `L2VA`：1 个 `Picture`（尾帧）；
- `FL2VA`：2 个 `Picture`（首帧 + 尾帧）；
- `Ref2VA`：至少 1 个 `Subject` / `Picture` / `Video` / `Audio`，每个需要 `description`。
- `role` 可选：`Picture`、`Subject`、`Video`、`Audio`；`kind`：`image` / `video` / `audio`（与 role 匹配）。

## 与云端提交的衔接

重写完成后，把输出目录的 `prompt.txt` 传给现有云端生成入口：

| 提示词任务 | 对应 `h3-cloud.mjs generate` 参数 |
|---|---|
| T2VA | 无图片参数（文生视频） |
| I2VA | `--first-frame-image <首帧图>` |
| L2VA | `--last-frame-image <尾帧图>` |
| FL2VA | `--first-frame-image <首帧>` + `--last-frame-image <尾帧>` |
| Ref2VA | `--reference-image <参考图>` 可重复 1–9 次 |

```powershell
.\scripts\h3.ps1 cloud generate --config config\minimax-h3-cloud\config.json `
  --aspect-ratio 16:9 --duration-seconds 10 --megapixels 0.98 `
  --prompt-file data\prompt-rewriter\<时间>-T2VA\prompt.txt
```

注意：5090-64GB 候选配置不要运行 15 秒 0.9MP 及以上组合；任务结束保持自动关机。
