# MiniMax H3 插件入口封装（PowerShell）
# 用法：.\scripts\h3.ps1 <onboard|provision|cloud> [参数...]
# 示例：.\scripts\h3.ps1 cloud generate --aspect-ratio 16:9 --duration-seconds 10 --megapixels 0.98 --prompt-file tmp\prompt.txt
. (Join-Path $PSScriptRoot "env.ps1")

$RuntimeDir = Join-Path $ProjectRoot "vendor\MiniMax-H3-Cloud\plugins\minimax-h3-cloud\runtime"
if ($args.Count -lt 1) {
  Write-Host "用法: h3.ps1 <onboard|provision|cloud> [参数...]"
  exit 1
}

$cmd = $args[0]
$rest = @()
if ($args.Count -gt 1) { $rest = $args[1..($args.Count - 1)] }

$scriptPath = switch ($cmd) {
  "onboard"   { Join-Path $RuntimeDir "scripts\h3-onboard.mjs" }
  "provision" { Join-Path $RuntimeDir "scripts\h3-provision.mjs" }
  "cloud"     { Join-Path $RuntimeDir "scripts\h3-cloud.mjs" }
  "comfy"     { Join-Path $RuntimeDir "scripts\h3-comfy.mjs" }
  "diagnose"  { Join-Path $RuntimeDir "scripts\h3-transport-diagnose.mjs" }
  default     { $null }
}
if (-not $scriptPath) {
  Write-Host "未知子命令: $cmd（可用：onboard / provision / cloud / comfy / diagnose）"
  exit 1
}

& node $scriptPath @rest
exit $LASTEXITCODE
