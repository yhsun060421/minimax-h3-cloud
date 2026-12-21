# AGENTS.md · 通用 Agent 入口

本仓库是**通用影视生产架构**（v2.3，MIT License，公开开源）：只负责通过自然语言把剧本/提示词变成成片；不包含网页、画布、Tailscale 或大智平台运行代码。具体作品放在独立子文件夹 `作品N/`（本地，gitignored），不属于架构本体。

## 给 Agent 的启动指令

1. 先读 `CLAUDE.md`（通用系统提示词与内化优化路径）和 `docs/agent-playbook.md`（通用一条龙操作手册）。
2. 再读用户本次需求与素材（剧本/分镜/参考图/自然语言要求）。
3. 按 `docs/agent-playbook.md` 的 6 个阶段执行：
   **获取提示词和剧本 → 运行 Skill → 构建 MiniMax 提示词 → 生成 → 制作特效/声音/字幕/合成 → QC 与交付**。
4. 需要环境自检时运行：`.venv\Scripts\python.exe scripts\doctor.py`（不打印密钥）。
5. 真实密钥只在 gitignored 的 `config/*/config.json` 或环境变量中；仓库只提交 `*.example.json`。**不要打印/回显/提交任何 Key**。
6. 付费云任务默认自动关机；不重复提交已有成功产物；不覆盖旧版成片。
7. QC 必须诚实：自动 PASS 与人工 `pending` 分开写；未人工检查的总体状态写 `INCOMPLETE`。
8. 不在架构文档/通用脚本中写某个具体作品的专属提示词、人物/台词/时间码；作品专属内容放 `作品N/`。
9. **做音效前必须先调用 sound skill**：`python scripts/sound_skill.py freesound "<English query>" --license cc0 --urls` 搜索候选，再用 `get` 下载；记录来源/许可（CC0 优先），禁止跳过 skill 直接自造音效。

## 自然语言示例

```text
请按本仓库通用架构制作一条视频：
剧本是 <path/to/script.docx>，参考图在 <path/to/refs/>。
输出 <画幅>、<帧率>、<时长>。
先做 Skill 分析出镜头表 → h3_prompt.py 构建并校验 H3 官方提示词 →
HappyWan official 或 MiniMax H3 生成镜头 + 真实首尾帧桥段 →
豆包 3.0 统一配音 + **先用 sound skill 检索/下载 Freesound CC0 配乐/SFX** + Ink V3 Hero 字幕/片名 →
合成、QC、输出 manifest 与成片到作品目录（如 作品1/项目数据/<work-id>/output/）。
```

## 关键文档

- `CLAUDE.md`：通用系统提示词 / 硬规则 / 内化优化路径
- `docs/agent-playbook.md`：通用自然语言一条龙工作手册与脚本清单
- `docs/skills-internalized.md`：内化的影视 Skill 与导演规则（通用）
- `config/README.md`：API Key 填写位置
