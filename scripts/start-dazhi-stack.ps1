# 启动大智创作平台 Web 栈（优云 MiniMax H3 桥接 + 大智服务 + Tailscale 访问代理）
# 使用 WMI 创建脱离当前终端会话的常驻进程，关闭 PowerShell 不会退出。
# 用法：powershell -ExecutionPolicy Bypass -File scripts\start-dazhi-stack.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$services = @(
  @{ Name = 'film-agent'; Cmd = (Join-Path $root 'scripts\run-dazhi-film-agent.cmd'); Pattern = 'run-dazhi-film-agent\.cmd'; Port = 8191; Url = 'http://127.0.0.1:8191/health' },
  @{ Name = 'comfyui-gateway'; Cmd = (Join-Path $root 'scripts\run-dazhi-gateway.cmd'); Pattern = 'run-dazhi-gateway\.cmd'; Port = 8190; Url = 'http://127.0.0.1:8190/health' },
  @{ Name = 'h3-minimax-bridge'; Cmd = (Join-Path $root 'scripts\run-h3-minimax-bridge.cmd'); Pattern = 'run-h3-minimax-bridge\.cmd'; Port = 18900; Url = 'http://127.0.0.1:18900/health' },
  @{ Name = 'dazhi-proxy'; Cmd = (Join-Path $root 'scripts\run-dazhi-proxy.cmd'); Pattern = 'run-dazhi-proxy\.cmd'; Port = 3000; Url = 'http://127.0.0.1:3000/' }
)

function Get-StackProcess([string]$pattern) {
  Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -and $_.CommandLine -match [regex]::Escape($root) -and $_.CommandLine -match $pattern }
}

function Test-Port([int]$port) {
  try {
    $client = New-Object System.Net.Sockets.TcpClient
    $iar = $client.BeginConnect('127.0.0.1', $port, $null, $null)
    $ok = $iar.AsyncWaitHandle.WaitOne(800, $false)
    if ($ok) { $client.EndConnect($iar) }
    $client.Close()
    return $ok
  } catch { return $false }
}

New-Item -ItemType Directory -Force -Path (Join-Path $root 'logs'), (Join-Path $root 'state') | Out-Null

foreach ($svc in $services) {
  $running = @(Get-StackProcess $svc.Pattern)
  if ($running.Count -gt 0) {
    Write-Host ("[跳过] {0} 已在运行 (PID {1})" -f $svc.Name, (($running | ForEach-Object ProcessId) -join ','))
    continue
  }
  if (-not (Test-Path $svc.Cmd)) { throw "缺少启动脚本：$($svc.Cmd)" }
  $wmi = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = ('cmd.exe /c "' + $svc.Cmd + '"') }
  if ($wmi.ReturnValue -ne 0) { throw "启动 $($svc.Name) 失败：ReturnValue=$($wmi.ReturnValue)" }
  Write-Host ("[启动] {0} (PID {1})" -f $svc.Name, $wmi.ProcessId)
  $deadline = (Get-Date).AddSeconds(15)
  while ((Get-Date) -lt $deadline) {
    if (Test-Port $svc.Port) { break }
    Start-Sleep -Milliseconds 400
  }
}

Write-Host ''
Write-Host '--- 端口探测 ---'
foreach ($svc in $services) {
  $ok = Test-Port $svc.Port
  Write-Host ("{0,-20} 127.0.0.1:{1,-6} {2}" -f $svc.Name, $svc.Port, $(if ($ok) { 'UP' } else { 'DOWN' }))
}
Write-Host ''
Write-Host '访问地址（需在同一 Tailscale tailnet 内）：'
Write-Host '  http://100.108.46.6:3000/app/workspace?mode=canvas'
Write-Host '  （项目直达：&project=058ec7ff-61d3-417f-abab-1a808f978c23&scopeId=a86574f2-c829-4a15-8c67-56f5bfd0ec03）'
Write-Host '云端实例由 MiniMax H3 桥接在每次生成时自动开机，生成完自动关机。'
