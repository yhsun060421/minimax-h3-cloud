# 内化的影视 Skill 与导演规则（通用）

> 「文娱岛 AI 影视 Skills 学生分享包」已移至 `local-backup/`（gitignore）备份，方法论已内化到 `CLAUDE.md`、`docs/agent-playbook.md`；
> **sound skill 已直接内嵌到本仓库 `.claude/skills/sound/`**（入口 `scripts/sound_skill.py`），制作音效时必须先使用它。本文件只记录通用规则，不绑定任何具体作品。

## 1. Skill 对应关系

| Skill | 内化到仓库的通用规则 | 落点 |
|---|---|---|
| `ai-film-router` | 先判断项目类型（T2VA / I2VA / L2VA / FL2VA / Ref2VA / 长片），再选工具链；不把原始散文直接丢给 H3 | `CLAUDE.md`、`docs/agent-playbook.md`、`scripts/h3_prompt.py` |
| `h3-script-video-prompter` | 剧本 → 镜头表：时间区间、景别、动作、主运镜、焦段、轴线、焦点、出点转场；连续镜头不硬拆 | 作品规划脚本 + `project.json` schema |
| `h3-prompt-writing` | H3 官方三字段 / Ref2VA 六段；禁字/禁水印/禁叠加图形；非叙事音乐 `N/A` | `scripts/h3_prompt.py`、`vendor/MiniMax-H3-Prompt-Rewriter/` |
| 导演/摄影规则 | 节奏、轴线、连续性、情绪递进；主观视角/客观视角边界 | 作品规划脚本 + `CLAUDE.md` 一致性原则 |
| `neoimage-prompt-engine` | 资产/关键帧提示词：身份锚点 + 场景/服装/道具连续性；参考图只锁特征不做拼版 | `scripts/hualong_image.py`、`scripts/film_v2_core.py keyframes` |
| **sound skill（vibe-motion/sound，已内嵌）** | **制作音效前先用 sound skill 在 Freesound 检索并优先下载 CC0 真实素材**；比较下载量/评分/描述/时长/许可；记录署名；BGM 连续、SFX 独立分轨 | `.claude/skills/sound/`、`scripts/sound_skill.py`、作品 `audio/freesound/attribution.json` |

## 2. 通用硬规则（跨作品沉淀）

1. **先 Skill / 分镜，后生成**：先结构化剧本、人物、场景、连续性，再生成关键帧/视频/声音/文字。
2. **镜头级控制**：每镜明确主动作、主运镜、焦段、轴线、焦点、出点转场；连续镜头保持完整；段间用真实首尾帧 FL2VA 桥段，桥段不夹断对白。
3. **画面/声音/文字三轨分离**：
   - 画面：H3 / HappyWan official 生成，提示词禁止文字、字幕、标志、水印、叠加图形；`non_diegetic_music: N/A`；
   - 声音：全片一条连续原创 BGM + 独立 SFX + 环境底噪 + 统一配音，48kHz stereo、-14 LUFS、真峰值 ≤ -1 dBTP；
   - 文字：Ink V3 Hero / 参考风格双语字幕由代码渲染为透明层（ProRes 4444 Alpha），不交给视频模型出字。
4. **视角规则**：按作品要求定义；如第一人称 POV，则 camera 即主角眼睛，除真实镜面外不出现主角脸、眼镜、口鼻或第三人称视角。
5. **参考图绑定**：人物参考图锁身份/发型/服装；场景参考图只锁空间结构、光向、氛围，不做拼版首帧；用户指定的画面状态/禁用项写入对应镜头提示词。
6. **音效来源**：任何音效/BGM 素材制作前，先运行 `scripts/sound_skill.py` 搜索 Freesound；优先 CC0 真实素材并记录 attribution；只有无合适素材或用户明确要求时才程序化合成。
7. **声线统一**：同一角色固定同一 TTS 音色与情绪指令；H3 CLI 不支持音频参考时，不声称声纹克隆；每个角色尽量一次原生表演或统一后期配音。
8. **字幕完整性**：所有语音必须有对应字幕；重要台词/标题做动效大字，次要角色做底部字幕；字幕与画面剧情不一致时宁可不加。
9. **QC 诚实**：自动检查 PASS 与人工听审/OCR/场景/声纹/桥段语义 pending 分开报告；总体 `INCOMPLETE` 不得写成通过。
10. **安全与成本**：密钥只存 gitignored 配置或环境变量；不打印/提交；付费云资源先查库存/价格/余额，默认自动关机。
