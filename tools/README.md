# tools/ 本地工具说明

- `tools/ffmpeg/bin/` 用于放置本地 `ffmpeg.exe` / `ffprobe.exe`（Windows）。该目录体积约 210MB，已加入 `.gitignore`，**不提交 GitHub**。
- 也可以把 ffmpeg 安装到系统 PATH；`scripts/doctor.py` 会自动检查。
- 所有视频脚本默认从 `tools/ffmpeg/bin/` 读取 ffmpeg/ffprobe；`node` 使用系统 Node.js 18+。
- 上游依赖 `vendor/MiniMax-H3-Cloud/` 与 `vendor/MiniMax-H3-Prompt-Rewriter/` 已随仓库提供（只读）。
