# 大智创作平台 Web 化部署说明（MiniMax H3 云端接入）

> 授权范围：依据项目根目录中的《大智创作平台-著作权授权书》（授权人：刘大智；被授权人：孙毅恒，2026-12-16），
> 仅用于**非商业教学 / 课堂 / 学习研究**：可反编译、调试、打补丁、去除功能限制或授权校验、二次开发，
> 并部署在本机及 Tailscale 内网供课堂成员通过网页访问，接入 MiniMax H3。授权书原件留在本机，不提交到 GitHub。

## 1. 架构

```
队友浏览器
  └─ Tailscale 内网 → http://100.108.46.6:3000  (scripts/dazhi_proxy.mjs，反代+Host改写+polyfill)
       └─ 127.0.0.1:8191  film-agent（大智工作台 UI + 项目/任务 API + 画布静态托管）
            ├─ 画布 iframe（infinite-canvas，浏览器本地保存）
            ├─ 127.0.0.1:8190  comfyui-gateway（大智自带 ComfyUI 网关；本机无本地 ComfyUI 时降级）
            └─ 云视频 Provider → 127.0.0.1:18900  h3-minimax-bridge
                 └─ h3-cloud.mjs generate：优云 5090 自动开机 → 生成 → 下载 → 自动关机
```

- 网页服务器只负责网站与任务编排，**模型算力仍在优云智算**（实例 `cpod-1yygm8s7z9o4`，5090-64GB）。
  云端关机时大智网页和已有画布仍可打开，只是不能发起新的模型生成。
- 每次生成由桥接调用 `h3-cloud.mjs generate`：自动启动实例、设置 30 分钟兜底关机、任务结束自动关机；
  实测 2 秒 16:9 768P 文生视频约 2 分 40 秒完成并回到 `stopped`。

## 2. 目录与文件

| 路径 | 说明 |
|---|---|
| `vendor/DazhiApp/` | 从 `大智创作平台-0.1.0-安装包.exe` 解包的应用文件（体积大，已 gitignore） |
| `vendor/DazhiApp/app/resources/film-agent/` | 大智制作服务（Node，端口 8191）与服务端 UI |
| `vendor/DazhiApp/app/resources/infinite-canvas/web/dist/` | 无限画布静态文件 |
| `vendor/DazhiApp/app/resources/comfyui-gateway/` | 画布网关（Node，端口 8190） |
| `config/dazhi/film-agent.config.json` | film-agent 配置（端口、数据目录、技能目录） |
| `scripts/dazhi_proxy.mjs` | Tailscale 内网访问反代（0.0.0.0:3000 → 127.0.0.1:8191） |
| `scripts/h3_minimax_bridge.mjs` | MiniMax Video-V2 协议桥（127.0.0.1:18900 → h3-cloud.mjs） |
| `scripts/run-dazhi-film-agent.cmd` 等 | 四个单服务启动脚本（WMI 常驻调用） |
| `scripts/start-dazhi-stack.ps1` | 一键启动四个服务（已在运行则跳过） |
| `scripts/stop-dazhi-stack.ps1` | 只停止本项目路径下的四个服务进程 |
| `scripts/status-dazhi-stack.ps1` | 查看进程/端口/HTTP/Tailscale/云实例状态 |
| `data/dazhi/data/` | 大智项目库、任务记录、画布媒体、云视频配置（**含密钥，gitignore**） |
| `data/h3-minimax-bridge/jobs/` | 每次云视频桥接任务目录与下载成片 |
| `logs/dazhi-*.log`、`logs/h3-minimax-bridge.log` | 运行日志 |

## 3. 启动、停止、状态

```powershell
# 一键启动（WMI 脱离当前终端会话常驻，关掉 PowerShell 不退出）
powershell -ExecutionPolicy Bypass -File scripts\start-dazhi-stack.ps1

# 查看状态（端口、Tailscale IP、云实例是否 stopped）
powershell -ExecutionPolicy Bypass -File scripts\status-dazhi-stack.ps1

# 停止本地 Web 栈（不影响云端实例；云实例正常生成结束后已自动关机）
powershell -ExecutionPolicy Bypass -File scripts\stop-dazhi-stack.ps1
```

访问入口（本机或同一 Tailscale tailnet 的队友）：

- 主界面/画布：`http://100.108.46.6:3000/app/workspace?mode=canvas`
- 本项目直达：
  `http://100.108.46.6:3000/app/workspace?mode=canvas&project=058ec7ff-61d3-417f-abab-1a808f978c23&scopeId=a86574f2-c829-4a15-8c67-56f5bfd0ec03`
- Tailscale MagicDNS 别名：`http://cabbage.taild84d04.ts.net:3000`、`http://cabbage:3000`

> Windows 系统代理（sing-box，`127.0.0.1:12450`）默认会拦 `100.*` 地址。
> 已把 `100.*;*.ts.net;cabbage` 加入 HKCU `Internet Settings\ProxyOverride` 并刷新 WinINet。
> 队友机器如果也开了代理，需要在代理绕过列表中加入 `100.*;*.ts.net`。

## 4. 云端视频模型配置

大智平台内配置路径：`模型设置 → 云端视频`（或直接写 `/api/agent/videos/config`）：

- Provider：`minimax-video-v2`
- Base URL：`http://127.0.0.1:18900`（大智到本地桥接，同一台机器）
- Model：`MiniMax-H3`
- API Key：`local-bridge-key`（仅占位，真实凭证只在优云 `config/compshare/config.json`，不进入大智）
- 24 小时上限：20，超时：1800 秒

模型节点绑定：因 Base URL 不是官方 `api.minimax.io`，需要在大智「模型设置」里确认通道绑定一次；
本机已写入 `data/dazhi/data/media-model-bindings.json`（`profileId=minimax-h3`，操作 `generate`）。

测试记录（2026-12-16）：

- 项目：`058ec7ff-61d3-417f-abab-1a808f978c23`（MiniMax H3 短剧画布）
- 创作空间：`a86574f2-c829-4a15-8c67-56f5bfd0ec03`
- 画布：`AhlAdVNvICph3SKi5ovyR`（项目默认画布已指向它）
- 视频节点：`dz-h3-test-2s`，标题「MiniMax H3 · 2 秒测试视频（橘猫看日落）」
- 云任务：`442fff0f-896d-416c-a879-fbd1bffd6563`，状态 `completed`
- 成片：2.333 秒、1344×768、H.264 + AAC，379,883 字节
- 云实例：`cpod-1yygm8s7z9o4`，生成后 `stopped`
- 归档：`outputs/MiniMax-H3-2s-test.mp4`、`outputs/MiniMax-H3-2s-test-canvas.png`

## 5. 本地补丁清单（均为最小改动）

> 解包后的 `vendor/DazhiApp/` 不提交 GitHub，重新解包后需按下表重新打补丁。

| 文件 | 补丁 |
|---|---|
| `app/resources/film-agent/ui/native-video-profiles.js` | H3 `duration` 下限 4/5 → 2 |
| `app/resources/film-agent/ui/media-model-profiles.js` | 通用 `duration` 下限 4 → 2 |
| `app/resources/film-agent/service/minimax-video-compiler.mjs` | 编译校验 `duration` 下限 → 2 |
| `app/resources/film-agent/service/model-capability-registry.mjs` | hailuo/minimax-h3 能力表 `duration.min` 4 → 2 |
| `app/resources/film-agent/service/native-video-contract.mjs` | 允许 `http://127.0.0.1/localhost/[::1]` 作为本地原生视频 API base URL |
| `app/resources/film-agent/service/cloud-videos.mjs` | ① `safeVideoDownload` 允许回环 http 下载；② minimax-video-v2 无 operationSpec 时自动补 `generate` 规格 |
| `app/resources/infinite-canvas/web/dist/config.js` | `LOCAL_GATEWAY_URL` 改为当前主机 `:8190`，供 Tailscale 地址访问 |
| `app/resources/infinite-canvas/web/dist/assets/index-DaFqhjE5.js` | 放开画布对 loopback/平台来源的硬校验（`G1`/`vEe`/`SHe`），允许 Tailscale 同源反代访问 |
| `scripts/dazhi_proxy.mjs` | 反代 3000→8191；改写 Host/Origin/Referer；改写 connection.json 的 url；注入 crypto.randomUUID 与 navigator.locks polyfill（非 HTTPS 上下文） |
| `scripts/h3_minimax_bridge.mjs` | 本地 MiniMax Video-V2 协议桥 18900：接收大智云视频任务并调用 `h3-cloud.mjs generate` |

## 6. 画布存储说明

- 大智无限画布的节点数据保存在**浏览器本地存储（IndexedDB/localForage）**，服务端只保存项目绑定、
  画布媒体文件（`data/dazhi/data/canvas-media/`）和任务记录。
- 因此当前测试画布（含 H3 视频节点）在配置它的浏览器（Tabbit 的这台机器）里刷新后仍在；
  队友用另一台电脑打开同一网址时会看到空画布库，需要自行新建画布或导入画布。
- 若要在另一台浏览器复现测试结果：可在自己浏览器新建画布后，从项目内
  `outputs/MiniMax-H3-2s-test.mp4` 上传/导入该成片，或直接用网页里的「模型设置」调用云端 H3 生成。

## 7. 故障排查

- 网页 502：先 `scripts\status-dazhi-stack.ps1` 看 8191 服务与 3000 代理是否 UP。
- 页面报 `crypto.randomUUID is not a function`：确认代理已重启且注入脚本
  `/__dazhi_crypto_polyfill.js` 返回 200（旧版注入有缓存时强制刷新 Ctrl+F5）。
- 画布保存报「当前环境不支持跨窗口存储锁」：确认代理注入的 `navigator.locks` polyfill 已生效。
- 生成报「参数无效：生成秒数」：确认 `native-video-profiles.js` 与 `media-model-profiles.js` 的时长下限为 2。
- 生成报 `media_channel_binding_required`：在大智模型设置里重新确认 `minimax-h3` 通道绑定，或检查
  `data/dazhi/data/media-model-bindings.json` 是否存在 `profileId=minimax-h3`、`model=MiniMax-H3`。
- 生成后确认云端已关机：
  `powershell -ExecutionPolicy Bypass -File scripts\h3.ps1 cloud status --config config\minimax-h3-cloud\config.json`
  输出中 `state` 应为 `stopped`。
