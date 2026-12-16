# 启动 Toonflow Web 总服务器 + 本地 H3 桥接服务（PowerShell）
# 说明：Toonflow 只负责网站/画布；真正调用 MiniMax H3 时由 h3-bridge 调 h3-cloud.mjs 使用优云算力。
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Force -Path (Join-Path $root "logs"), (Join-Path $root "state"), (Join-Path $root "data\toonflow"), (Join-Path $root "data\toonflow\workspaces") | Out-Null

function Test-Http([string]$url) {
  try {
    $r = Invoke-WebRequest -Uri $url -TimeoutSec 3 -UseBasicParsing -ErrorAction Stop
    return ($r.StatusCode -ge 200 -and $r.StatusCode -lt 500)
  } catch { return $false }
}

# 1) h3-bridge: 127.0.0.1:18900
if (-not (Test-Http "http://127.0.0.1:18900/health")) {
  $node = (Get-Command node.exe -ErrorAction Stop).Source
  $p = Start-Process -FilePath $node -ArgumentList "scripts\h3_bridge.mjs" -WorkingDirectory $root -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $root "logs\h3-bridge.log") -RedirectStandardError (Join-Path $root "logs\h3-bridge.err.log") -PassThru
  Set-Content -Path (Join-Path $root "state\h3-bridge.pid") -Value $p.Id -Encoding ascii
  $ok = $false
  for ($i = 0; $i -lt 20; $i++) { Start-Sleep -Milliseconds 500; if (Test-Http "http://127.0.0.1:18900/health") { $ok = $true; break } }
  Write-Host ("h3-bridge: " + $(if ($ok) { "started pid=$($p.Id)" } else { "FAILED" }))
} else { Write-Host "h3-bridge: already running" }

# 2) Toonflow Web + Server: 0.0.0.0:3000
if (-not (Test-Http "http://127.0.0.1:3000/")) {
  $bun = (Get-Command bun.exe -ErrorAction Stop).Source
  $env:TOONFLOW_DATA_DIR = Join-Path $root "data\toonflow"
  $env:TOONFLOW_SERVER_PORT = "3000"
  $p = Start-Process -FilePath $bun -ArgumentList "build\server\index.js" -WorkingDirectory (Join-Path $root "vendor\Toonflow-app") -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $root "logs\toonflow-server.log") -RedirectStandardError (Join-Path $root "logs\toonflow-server.err.log") -PassThru
  Set-Content -Path (Join-Path $root "state\toonflow.pid") -Value $p.Id -Encoding ascii
  $ok = $false
  for ($i = 0; $i -lt 40; $i++) { Start-Sleep -Milliseconds 500; if (Test-Http "http://127.0.0.1:3000/") { $ok = $true; break } }
  Write-Host ("Toonflow: " + $(if ($ok) { "started pid=$($p.Id)" } else { "FAILED（查看 logs\toonflow-server.err.log）" }))
} else { Write-Host "Toonflow: already running" }

Write-Host "本地访问: http://127.0.0.1:3000"
Write-Host "Tailscale 访问: http://100.108.46.6:3000"
