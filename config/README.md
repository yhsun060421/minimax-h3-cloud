# 配置与 API Key 填写位置

> **安全规则：真实密钥只写入本目录下被 `.gitignore` 忽略的本地配置文件；不要写入源码、文档、日志、截图或提交记录。**
> 仓库只提交 `*.example.json` 模板和 `api_profiles.json`（其中只保存环境变量名）。

## 1. 复制模板

```powershell
Copy-Item config\compshare\config.example.json config\compshare\config.json
Copy-Item config\hualong\config.example.json config\hualong\config.json
Copy-Item config\volcengine\config.example.json config\volcengine\config.json
Copy-Item config\minimax-h3-cloud\config.example.json config\minimax-h3-cloud\config.json
```

## 2. 各文件填写位置

| 文件（本地，gitignored） | 字段 | 用途 |
|---|---|---|
| `config/compshare/config.json` | `profiles.<profile>.public_key` / `private_key` | 优云智算 CompShare AccessKey ID / Secret |
| `config/minimax-h3-cloud/config.json` | `provider.resourceId` 等 | MiniMax H3 云端实例 ID、部署绑定、资源规格；不含 API Key |
| `config/hualong/config.json` | `apiKey` | 火龙 API：GPT-Image-2.6 关键帧 / 资产图 / HappyWan official 视频 |
| `config/volcengine/config.json` | `apiKey` / `accessKeyId` / `secretAccessKey` / `speechApiKey` | 火山方舟与豆包语音合成 3.0 |
| `config/tongyi/config.json` | `accessKeyId` / `accessKeySecret` | 通义（可选，旧实验） |
| `config/comfyui-user/minimax_h3_rewriter/api_profiles.json`（已提交） | `profiles[].secret.kind = "environment"`，`secret.name = "DEEPSEEK_API_KEY"` | 提示词重写器 DeepSeek API；密钥只从环境变量读取 |

## 3. 环境变量方式

```powershell
# 提示词重写器 DeepSeek（可选）
$env:DEEPSEEK_API_KEY = "YOUR_DEEPSEEK_API_KEY"
# 通用：如把 ffmpeg 放在其他位置，可按需加入 PATH
```

## 4. 已忽略文件清单（见根目录 `.gitignore`）

- `config/compshare/config.json`、`config/compshare/ssh-cache.json`
- `config/minimax-h3-cloud/config.json`
- `config/hualong/`、`config/volcengine/`、`config/tongyi/`
- `config/comfyui-user/minimax_h3_rewriter/api_secrets.*`
- `local-backup/`（软件安装包、授权书、技能备份）
- `data/`、`state/`、`logs/`、`outputs/`、`tmp/`、`v3素材/`、`v4素材/`、`v5素材/`、`恐怖片素材/`
