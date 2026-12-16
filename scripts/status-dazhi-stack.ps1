# 查看大智创作平台 Web 栈状态
# 用法：powershell -ExecutionPolicy Bypass -File scripts\status-dazhi-stack.ps1

$root = Split-Path -Parent $PSScriptRoot
$checks = @(
  @{ Name = 'film-agent';      Match = 'film-agent.*server\.mjs|run-dazhi-film-agent\.cmd'; Url = 'http://127.0.0.1:8191/health' },
  @{ Name = 'comfyui-gateway'; Match = 'comfyui-gateway.*server\.js|run-dazhi-gateway\.cmd'; Url = 'http://127.0.0.1:8190/health' },
  @{ Name = 'dazhi-proxy';     Match = 'dazhi_proxy\.mjs|run-dazhi-proxy\.cmd'; Url = 'http://127.0.0.1:3000/canvas' },
  @{ Name = 'h3-minimax-bridge'; Match = 'h3_minimax_bridge\.mjs|run-h3-minimax-bridge\.cmd'; Url = 'http://127.0.0.1:18900/health' }
)

Write-Host '--- 大智 Web 栈进程 ---'
foreach ($c in $checks) {
  $procs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -match [regex]::Escape($root) -and $_.CommandLine -match $c.Match }
  $pidText = if ($procs) { ($procs | ForEach-Object ProcessId) -join ',' } else { '-' }
  $http = 'ERR'
  try {
    $code = & curl.exe -s -o NUL -w '%{http_code}' --max-time 3 $c.Url 2>$null
    if ($code) { $http = [string]$code }
  } catch { $http = 'ERR' }
  Write-Host ("{0,-20} PID={1,-12} HTTP={2}" -f $c.Name, $pidText, $http)
}

Write-Host ''
Write-Host '--- Tailscale ---'
try {
  $ts = Get-Command tailscale -ErrorAction Stop
  & $ts.Source ip -4 2>$null | ForEach-Object { Write-Host ("Tailscale IP: " + $_) }
} catch {
  Write-Host '未找到 tailscale 命令（如果已安装但不在 PATH，可忽略）'
}

Write-Host ''
Write-Host '--- 云端实例 ---'
try {
  Push-Location $root
  & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'scripts\h3.ps1') cloud status --config (Join-Path $root 'config\minimax-h3-cloud\config.json') 2>$null | Select-String -Pattern '"state"|"resourceId"|"providerState"' | Select-Object -First 4 | ForEach-Object { Write-Host $_.Line.Trim() }
} catch {
  Write-Host '云端状态查询失败（不影响网页服务）'
} finally {
  Pop-Location
}
