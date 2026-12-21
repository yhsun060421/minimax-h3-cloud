# 最终交付：V5 参考旁白融合版（white-gloves-v5-refcut）

> 这是《白手套》V5 的最终版本。V1–V4 已按用户要求删除；V5 原版与 fixed 中间版仍保留在 `data/film-projects/` 供对照。

## 成片

- 路径：`data/film-projects/white-gloves-v5-refcut/output/white-gloves-v5-refcut.mp4`
- 规格：1280×720 / 24fps / **3236 帧 / 134.833333s** / 40,603,651 bytes
- sha256：`8e1b630c36a0fc8673113c634f2ad60940d2abc0b3579703f2c2344113a6c08e`
- 音频：AAC 48kHz 立体声；响度约 **-14.52 LUFS / -1.35 dBTP**
- 质检：`output/qc_report.json` 自动 PASS；总体 INCOMPLETE（旁白听感、字幕一致性、字体一致性、片尾转场/BGM 听感、片尾镜头观感 5 项人工 pending）
- 预览：`output/v5_refcut_preview.jpg`、`output/preview_frames/`
- 参考视频归档：`input/reference.mp4`
- 依赖清单：`output/white-gloves-v5-refcut.mp4.manifest.json`

## 最终版包含的修复

1. **参考旁白融合**：16 段旁白 / 19 条中英双语字幕（林默同声线豆包 3.0；只加与 V5 画面剧情一致的内容）。
2. **双语字幕字体**：中文 Noto Serif SC Medium 35px + 字距 2px；英文 Times New Roman Italic 21px；白字轻阴影底部居中（按参考 1080p 字幕实测度量换算 720p）。
3. **猫字幕位置**：“好不乖的猫”放在猫抓袖子镜头（51.97–53.405s），不在喂猫条镜头。
4. **奖杯闷响**：116.68s 落点、3.0s 低沉长尾（Low-impact + DullThud + Boom 低通；额外 +2× 总约 3×；限幅 0.85/0.94）。
5. **旁白音量**：按原林默在最终混音中的电平放大约 2.6×，与原旁白窗口 RMS 对齐；整体 -0.8dB 控真峰值。
6. **片尾替换**：从 frame 3112（129.6667s）起替换为参考视频“即将上映”42 帧 + “白手套”82 帧；主体混音在“即将上映”处戛然而止（8ms 防爆音），片尾直接使用参考 MP4 98.9–104.0667s 音频。
7. **V5 fixed 底层修复**（已沿用）：删除 14–21s 捂眼、34–36s 暖色帧、52–62s 手摊开、67–69s 异常猫、118–128s 拿笔画画、145–155s“放开我”、177–179s 手部跳位；78–83s 裁剪多余左手；1:09 进场慢放；1:17 霓虹闪帧黑场覆盖；删除旧 G23 警员镜头并把林默独白移到 G24 手铐画面；G13 叹息独白 / G19 急切急促 / 老奶奶慈祥明亮声线；Freesound CC0 悲凉小提琴配乐。

## 全人物台词录音

- 位置：`data/film-projects/white-gloves-v5-refcut/output/白手套_V5_全人物台词录音.zip`
- 18 个 WAV（文件名即具体说话文字，如 `她把凶手的声音，留下来了。.wav`、`我是你丈夫。你敢举报我？.wav`）；豆包 3.0 生成，与 V5 声线/情绪提示词一致。
- 原始 WAV：`data/film-projects/white-gloves-word-dialogue/wav/`；说明见 `docs/film-v5-word-dialogue-audio.md`。

## 复现脚本

- `scripts/film_v5_refcut_build.py`：融合旁白/字幕/片尾并重建成片
- `scripts/film_v5_refcut_qc.py`：QC 与 manifest
- `scripts/film_v5_fixed_edit.py` / `_dialogue.py` / `_meta.py` / `_audio.py` / `_thud_boost.py`：V5 fixed 底层修复
- `scripts/film_v5_word_dialogue_audio.py`：Word 全人物台词录音
- 说明与历史：`docs/optimization-history-v1-v5.md`、`docs/agent-playbook.md`
