# V2 恐怖片动态字效与光学氛围层（Ink V3）

本轮仅重做字幕、片名和透明氛围叠加层；V2 H3 底片、桥段、对白、音乐与既有 V2 成片均保持不变。新版目标文件：

- `text/overlay/overlay_ink_v3_hero.mov`：3840×2160、24fps、ProRes 4444 Alpha。
- `output/white-gloves-4k-v2-ink-v3-hero.mp4`：新合成母版。
- `output/white-gloves-4k-v2-ink-v3-hero-canvas.mp4`：画布上传版。

## 艺术方向

避免统一黑体/纯红字/机械淡入淡出。Ma Shan Zheng 与 Zhi Mang Xing 两款 OFL 书法字库按镜头气质分配；每句按语义单独挑选强调词，强调字换字体并适度放大，色彩分别用氧化绯红、冷凝青白、旧金/琥珀、鲜血猩红或片名象牙白，而不是整句同色。片名「白手套」使用超大字级，副句独立排版。

GPU fragment shader 每帧按**片源绝对时间、cue 局部进度和桥段进度**分别驱动：带湍流域扰动的字形揭示、湿润边缘高光、沿笔画的墨渗/滴落、后段侵蚀与短促故障；全屏有克制的上下雾、胶片擦痕、灰烬、桥段边缘脉冲与指纹压力痕。特效为程序绘制，无素材站拼贴；视觉节奏只在边缘起伏，不替代底片剪辑，不遮关键表演。

版面位置在 `scripts/film_v2_ink.py` 的 `ART` 中逐 cue 校准；`EMPHASIS` 是逐句语义强调词。新增文案必须按原片镜头抽帧联系表检查安全区、人物脸/手/关键物件避让、全字可读，以及片名与副句不碰撞。

## 运行与验证

```powershell
.venv/Scripts/python.exe scripts/film_v2_ink.py --project white-gloves-v2
.venv/Scripts/python.exe -m unittest discover -s tests -p 'test_film_v2_ink.py' -v
```

正式命令默认只写独立 `overlay_ink_v3_hero.mov`；区间测试必须显式传 `--output`，不会误覆正式版。输出先写 `.partial.mov`，FFmpeg 成功后原子改名，依赖哈希写旁车。GL framebuffer 是 bottom-up，readback 必须翻转成 top-down；保留 `format=yuva444p10le`，不经过会压缩 Alpha 的 RGB 矩阵缩放。最终 QC 检查分辨率、fps、帧数、透明 Alpha、叠字 cue 中段可见性与输出哈希，并对全片抽帧人工复核。

## 参考

- Kyle Cooper《Se7en》片头：手工刮刻黑面字形并经胶片传输产生抖动/拖影的创作访谈：[Art of the Title](https://www.artofthetitle.com/title/seven/)。本项目仅借鉴“材质与光学扰动”的视觉原则，未复制片头素材。
- The Book of Shaders, Chapter 13 “Shapes”: fBm/turbulence 与 domain-warping 的程序纹理基础：[The Book of Shaders](https://thebookofshaders.com/13/)。
- 字体：Google Fonts `MaShanZheng` 与 `ZhiMangXing`，字体文件及 SIL Open Font License 随仓库保存于 `assets/fonts/`；按许可证保留版权与许可文本。


## Hero 大字版（2026-12-17）

每个 cue 的常规字与强调字分别使用两套许可书法字体；关键词字面加大 22%，主标字号上调，片名字级最大。字版先以 2× 分辨率栅格绘制再缩为 4K，强调词异色，添加可读描边；Shader 按词组方向显露、湿墨边缘/下坠、后段撕裂侵蚀，并保持片边雾、灰烬、擦痕/压力印等程序纹理。所有颜色都先从预览核对可读性，尤其浅背景。

新版命令：

```powershell
.venv/Scripts/python.exe scripts/film_v2_ink.py --project white-gloves-v2 --output data/film-projects/white-gloves-v2/text/overlay/overlay_ink_v3_hero.mov
```
