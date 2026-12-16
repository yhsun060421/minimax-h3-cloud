# 白手套 V2 新版画布媒体发布

本流程只使用 film-agent 的本机 bearer 认证和正常 `/api/creation/scopes`、`/api/canvas/media` API；不会编辑浏览器 IndexedDB、绕开验证或改动上游应用。V1 画布 `AhlAdVNvICph3SKi5ovyR` 不触碰。画布节点数据属于浏览器本地存储，所以生成的 `canvas-v2-export.json` 是素材清单/导入描述，不代表已经跨机器共享；通过画布网页的正式导入/添加媒体流程创建节点后，其他浏览器仍需导入该 JSON 或从共享媒体 URL 添加。

## 创建独立空间

```powershell
python scripts/film_v2_canvas.py --project white-gloves-v2 --stage keyframes --create-scope --resume
```

这会通过 API 创建独立 free-creation scope（稳定 intent，重复执行不会重复创建），不会绑定到现有 V1 项目。首次在正常工作台打开该 scope 的画布并新建画布项目后，将页面显示的 `canvasProjectId` 写入忽略数据文件 `data/film-projects/white-gloves-v2/output/canvas-v2-state.json`，或传 `--canvas-project-id`。不要直接编辑浏览器存储。

## 分阶段发布与续跑

```powershell
python scripts/film_v2_canvas.py --project white-gloves-v2 --stage keyframes --resume
python scripts/film_v2_canvas.py --project white-gloves-v2 --stage clips --resume
python scripts/film_v2_canvas.py --project white-gloves-v2 --stage final --resume
# 全部
python scripts/film_v2_canvas.py --project white-gloves-v2 --stage all --resume
```

`keyframes` 只选择 `keyframes/s??_*.png` 根目录的 accepted 图，不会包含 `keyframes/rejected-layout-v01/`。`clips` 收集 `clips/<shot>/video.mp4` 与 `bridges/<bridge>/video.mp4`；`final` 收集 `output/white-gloves-4k-v2-canvas.mp4`。不存在的素材跳过。每次成功上传后保存 SHA-256、URL 和本地相对路径，以 `--resume` 对相同内容复用，避免重复入库。单文件限制遵循服务端 256 MiB 上限。

发布结果：

- `output/canvas-v2-state.json`：ignored 本地状态/输入哈希映射，含 scope/项目/画布 id 与已上传资产；不得分享此文件（它不含 token，但属于本机状态）。
- `output/canvas-v2-export.json`：可移交/导入描述和稳定素材 URL 清单；按普通画布 UI 导入/添加节点，不直接改浏览器本地库。
- 可选 `productionnote.md` 被纳入描述节点；其它可选图像/音频 preview 需要以后添加明确路径映射，默认不猜测。

先用 `--dry-run` 查看将选中的文件和哈希，不上传：

```powershell
python scripts/film_v2_canvas.py --stage all --dry-run
```

安全限制：每次上传都从 `connection.json` 读取 token（不打印），取新 scope revision/lease 并携带到上传 API。scope-project 不匹配即停止。此脚本仅上传正常媒体、输出清单；不会自动调用付费生成服务，也不声称 IndexedDB 节点已持久化或跨设备同步。



## 已创建的 V2 画布（2026-12-17）

- scope：`9c1464db-5c67-45c3-bdd7-9447274ad748`；canvas project：`YWUfZ-XUW_vKRxl174UKg`。
- 本机网址：`http://127.0.0.1:8191/canvas/YWUfZ-XUW_vKRxl174UKg`。
- 已通过页面的多文件上传控件创建并验证 46 个节点：20 张新版关键帧、10 段叙事视频、9 段 H3 桥接视频、1 个画布版成片、6 段音频预览。
- 这 46 个网页节点保存在当前浏览器的 IndexedDB；媒体本身经本机正常媒体 API 入库。换浏览器/设备时不会自动复制画布节点，需使用 `output/canvas-v2-export.json` 和媒体 URL 清单重新导入/添加。
- 项目默认标题仍为“无限画布 1”；未对浏览器本地数据库做直接写入或改名补丁。
