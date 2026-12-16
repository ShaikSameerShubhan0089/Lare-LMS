# Stop what run-all.ps1 started.
$pidFile = Join-Path $PSScriptRoot ".run\pids.json"
if (-not (Test-Path $pidFile)) { Write-Host "nothing running (no .run\pids.json)"; exit 0 }
foreach ($p in (Get-Content $pidFile | ConvertFrom-Json)) {
  try { Stop-Process -Id $p.pid -Force -ErrorAction Stop; Write-Host "  stopped $($p.name) ($($p.pid))" }
  catch { Write-Host "  $($p.name) ($($p.pid)) not running" }
}
Remove-Item $pidFile
