# 停止大智创作平台 Web 栈（只停止本项目路径下的服务进程）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\stop-dazhi-stack.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$patterns = @(
  'run-dazhi-film-agent\.cmd',
  'run-dazhi-gateway\.cmd',
  'run-dazhi-proxy\.cmd',
  'run-h3-minimax-bridge\.cmd',
  'dazhi_proxy\.mjs',
  'h3_minimax_bridge\.mjs',
  'film-agent\\service\\server\.mjs',
  'comfyui-gateway\\src\\server\.js'
)

$procs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
  $cl = $_.CommandLine
  if (-not $cl) { return $false }
  if ($cl -notmatch [regex]::Escape($root)) { return $false }
  foreach ($p in $patterns) { if ($cl -match $p) { return $true } }
  return $false
}

if (-not $procs) {
  Write-Host '大智 Web 栈没有运行中的进程。'
  exit 0
}

foreach ($p in $procs | Sort-Object ProcessId -Descending) {
  try {
    Write-Host ("停止 PID {0} ({1})" -f $p.ProcessId, $p.Name)
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
  } catch {
    Write-Host ("跳过 PID {0}: {1}" -f $p.ProcessId, $_.Exception.Message)
  }
}

Start-Sleep -Milliseconds 600
Write-Host '已停止。云端实例请用 scripts\h3.ps1 status 确认是 stopped；桥接正常结束时会自动关机。'
