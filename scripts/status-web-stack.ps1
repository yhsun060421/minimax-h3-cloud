# 查看 Toonflow 与 h3-bridge 运行状态
function Show-Url($name, $url) {
  $code = & curl.exe -s -o NUL -w "%{http_code}" --max-time 4 $url 2>$null
  if ($code -match "^[23]") { Write-Host ("{0}: HTTP {1}" -f $name, $code) }
  else { Write-Host ("{0}: DOWN (HTTP {1})" -f $name, $code) }
}
Show-Url "h3-bridge" "http://127.0.0.1:18900/health"
Show-Url "Toonflow(local)" "http://127.0.0.1:3000/"
Show-Url "Toonflow(Tailscale)" "http://100.108.46.6:3000/"
Write-Host "--- cloud instance ---"
$root = Split-Path -Parent $PSScriptRoot
$env:XDG_CONFIG_HOME = Join-Path $root "config"
$env:XDG_DATA_HOME = Join-Path $root "data"
$env:XDG_STATE_HOME = Join-Path $root "state"
$env:COMPSHARE_CONFIG_FILE = Join-Path $root "config\compshare\config.json"
$env:COMPSHARE_CLI_PATH = Join-Path $root ".venv\Scripts\compshare.exe"
$env:MINIMAX_H3_SSH_ASKPASS_PATH = Join-Path $root ".venv\Scripts\compshare-ssh-askpass.exe"
& node (Join-Path $root "vendor\MiniMax-H3-Cloud\plugins\minimax-h3-cloud\runtime\scripts\h3-cloud.mjs") status --config (Join-Path $root "config\minimax-h3-cloud\config.json") 2>&1 | Select-String '"state"|"providerState"'
