# AGENTS.md · 通用 Agent 入口

本仓库是**纯视频 Agent 仓库**（v2.0）：只负责通过自然语言把剧本/提示词变成成片；不包含网页、画布、Tailscale 或大智平台运行代码。

## 给 Agent 的启动指令

1. 先读 `CLAUDE.md`（系统提示词与内化优化路径）和 `docs/agent-playbook.md`（一条龙操作手册）。
2. 再读用户本次需求与素材（剧本/分镜/参考图/自然语言要求）。
3. 按 `docs/agent-playbook.md` 的 6 个阶段执行：
   **获取提示词和剧本 → 运行 Skill → 构建 MiniMax 提示词 → 生成 → 制作特效/声音/字幕/合成 → QC 与交付**。
4. 需要环境自检时运行：`.venv\Scripts\python.exe scripts\doctor.py`（不打印密钥）。
5. 真实密钥只在 gitignored 的 `config/*/config.json` 或环境变量中；仓库只提交 `*.example.json`。**不要打印/回显/提交任何 Key**。
6. 付费云任务默认自动关机；不重复提交已有成功产物；不覆盖旧版成片。
7. QC 必须诚实：自动 PASS 与人工 `pending` 分开写；未人工检查的总体状态写 `INCOMPLETE`。

## 自然语言示例

```text
请读取 v5素材/最终版-白手套_剧本与24镜分镜表(2).docx 和参考图，
按本仓库 V5 流程生成 1280×720 / 16:9 / 24fps 成片：
先 Skill 分析出镜头表 → h3_prompt.py 构建并校验 H3 官方提示词 →
HappyWan official 或 MiniMax H3 生成 24 镜 + 23 桥 →
豆包 3.0 统一配音 + Freesound CC0 配乐/SFX + Ink V3 Hero 字幕/片名 →
合成、QC、输出 manifest 与成片到 data/film-projects/<新项目>/output/。
```

## 关键文档

- `CLAUDE.md`：系统提示词 / 硬规则 / V1→V5 内化优化路径
- `docs/agent-playbook.md`：自然语言一条龙工作手册与脚本清单
- `docs/optimization-history-v1-v5.md`：V1→V5 完整迭代记录（含用户提示词）
- `docs/skills-internalized.md`：内化的影视 Skill 与导演规则
- `docs/final-v5-delivery.md`：最终 V5 交付说明
- `config/README.md`：API Key 填写位置
