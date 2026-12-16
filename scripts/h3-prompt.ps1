# MiniMax H3 提示词重写器命令行入口（PowerShell）
# 用法：.\scripts\h3-prompt.ps1 <profiles|guides|build|rewrite|check> [参数...]
. (Join-Path $PSScriptRoot "env.ps1")
& "$ProjectRoot\.venv\Scripts\python.exe" "$ProjectRoot\scripts\h3_prompt.py" @args
exit $LASTEXITCODE
