# 停止 Toonflow Web 与 h3-bridge（只停止本项目记录的 PID）
$root = Split-Path -Parent $PSScriptRoot
foreach ($name in @("toonflow", "h3-bridge")) {
  $pidFile = Join-Path $root "state\$name.pid"
  if (Test-Path $pidFile) {
    $id = [int](Get-Content $pidFile -Raw).Trim()
    $proc = Get-Process -Id $id -ErrorAction SilentlyContinue
    if ($proc) {
      Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
      Write-Host "$name stopped (pid=$id)"
    } else {
      Write-Host "$name pid=$id not running"
    }
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
  } else {
    Write-Host "$name pid file missing"
  }
}
