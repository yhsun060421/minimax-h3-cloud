# 启动 Toonflow Web 总服务器 + 本地 H3 桥接服务（PowerShell）
# 说明：Toonflow 只负责网站/画布；真正调用 MiniMax H3 时由 h3-bridge 调 h3-cloud.mjs 使用优云算力。
# 使用 WMI Win32_Process.Create 启动，使进程脱离当前终端会话，关闭终端/工具后仍然常驻。
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Force -Path (Join-Path $root "logs"), (Join-Path $root "state"), (Join-Path $root "data\toonflow"), (Join-Path $root "data\toonflow\workspaces") | Out-Null

function Test-Http([string]$url) {
  $code = & curl.exe -s -o NUL -w "%{http_code}" --max-time 3 $url 2>$null
  return ($code -match "^(2|3)")
}

function Start-Detached([string]$cmdFile) {
  $command = 'cmd.exe /c "' + $cmdFile + '"'
  $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $command }
  if ($r.ReturnValue -ne 0) { throw "Win32_Process.Create failed for $cmdFile (ReturnValue=$($r.ReturnValue))" }
  return [int]$r.ProcessId
}

# 1) h3-bridge: 127.0.0.1:18900
if (-not (Test-Http "http://127.0.0.1:18900/health")) {
  [void](Start-Detached (Join-Path $PSScriptRoot "run-h3-bridge.cmd"))
  $ok = $false
  for ($i = 0; $i -lt 30; $i++) { Start-Sleep -Milliseconds 500; if (Test-Http "http://127.0.0.1:18900/health") { $ok = $true; break } }
  $pidValue = (Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*h3_bridge.mjs*" } | Select-Object -First 1).ProcessId
  if ($pidValue) { Set-Content -Path (Join-Path $root "state\h3-bridge.pid") -Value $pidValue -Encoding ascii }
  Write-Host ("h3-bridge: " + $(if ($ok) { "started pid=$pidValue" } else { "FAILED" }))
} else { Write-Host "h3-bridge: already running" }

# 2) Toonflow Web + Server: 0.0.0.0:3000
if (-not (Test-Http "http://127.0.0.1:3000/")) {
  [void](Start-Detached (Join-Path $PSScriptRoot "run-toonflow.cmd"))
  $ok = $false
  for ($i = 0; $i -lt 60; $i++) { Start-Sleep -Milliseconds 500; if (Test-Http "http://127.0.0.1:3000/") { $ok = $true; break } }
  $pidValue = (Get-CimInstance Win32_Process | Where-Object { $_.Name -eq "bun.exe" -and $_.CommandLine -like "*build\server\index.js*" } | Select-Object -First 1).ProcessId
  if ($pidValue) { Set-Content -Path (Join-Path $root "state\toonflow.pid") -Value $pidValue -Encoding ascii }
  Write-Host ("Toonflow: " + $(if ($ok) { "started pid=$pidValue" } else { "FAILED（查看 logs\toonflow-server.err.log）" }))
} else { Write-Host "Toonflow: already running" }

Write-Host "本地访问: http://127.0.0.1:3000"
Write-Host "Tailscale 访问: http://100.108.46.6:3000"
