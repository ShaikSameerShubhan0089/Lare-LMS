<#
  run-all.ps1 - start LARE locally: two processes.

    app     gateway + every service except the code runner (python -m monolith), :8000
    coding  the code runner, its own process (services/coding), :8016

  Usage:
    ./run-all.ps1                # init-db (idempotent) + start both, SQLite
    ./run-all.ps1 -SkipInit      # start without re-running init-db
    ./run-all.ps1 -DatabaseUrl "postgresql+psycopg://..."   # Postgres
    ./run-all.ps1 -RedisUrl "redis://localhost:6379/0"      # Redis event bus

  Logs: backend/.run/<name>.log   PIDs: backend/.run/pids.json   Stop: ./stop-all.ps1
#>
param(
  [switch]$SkipInit,
  [string]$DatabaseUrl = "",
  [string]$RedisUrl = ""
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "venv not found at $py (python -m venv .venv; .venv\Scripts\pip install -r requirements.txt -e libs)" }
$runDir = Join-Path $root ".run"
New-Item -ItemType Directory -Force -Path $runDir | Out-Null

# backend/.env (gitignored) -> environment of both processes.
$envFile = Join-Path $root ".env"
if (Test-Path $envFile) {
  foreach ($l in (Get-Content $envFile)) {
    $t = $l.Trim()
    if ($t -and -not $t.StartsWith("#") -and $t.Contains("=")) {
      $i = $t.IndexOf("="); Set-Item "env:$($t.Substring(0, $i).Trim())" $t.Substring($i + 1).Trim()
    }
  }
  Write-Host "  loaded .env" -ForegroundColor DarkCyan
}
if (-not $env:APP_ENV) { $env:APP_ENV = "development" }
if ($DatabaseUrl) { $env:DATABASE_URL = $DatabaseUrl }
if ($RedisUrl) { $env:REDIS_URL = $RedisUrl }
if ($env:REDIS_URL) { $env:EVENT_BUS_BACKEND = "auto" } elseif (-not $env:EVENT_BUS_BACKEND) { $env:EVENT_BUS_BACKEND = "http" }
$env:PYTHONPATH = "$root\libs;$root"
$env:CODING_URL = "http://127.0.0.1:8016"

# Code runner: own schema (Postgres) or own SQLite file.
$codingEnv = @{ SERVICE_NAME = "coding"; PORT = "8016"; DB_SCHEMA = "coding" }
if (-not $env:DATABASE_URL -or $env:DATABASE_URL.StartsWith("sqlite")) {
  New-Item -ItemType Directory -Force -Path (Join-Path $root ".data") | Out-Null
  $codingEnv.DATABASE_URL = "sqlite:///$($root.Replace('\','/'))/.data/coding.sqlite3"; $codingEnv.DB_SCHEMA = ""
}

function Start-Lare($name, $dir, $argList, $extraEnv) {
  $saved = @{}
  foreach ($k in $extraEnv.Keys) { $saved[$k] = [Environment]::GetEnvironmentVariable($k); Set-Item "env:$k" $extraEnv[$k] }
  if (-not $SkipInit) {
    $initArgs = if ($name -eq "app") { @("-m", "monolith", "init-db") } else { @("manage.py", "init-db") }
    & $py @initArgs | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Warning "init-db failed for $name" }
  }
  $log = Join-Path $runDir "$name.log"
  $p = Start-Process -FilePath $py -ArgumentList $argList -WorkingDirectory $dir -PassThru -WindowStyle Hidden `
         -RedirectStandardOutput $log -RedirectStandardError "$log.err"
  foreach ($k in $saved.Keys) { Set-Item "env:$k" $saved[$k] }
  Write-Host ("  started {0,-7} pid {1}" -f $name, $p.Id) -ForegroundColor Green
  return @{ name = $name; pid = $p.Id }
}

$pids = @()
Push-Location (Join-Path $root "services\coding")
$pids += Start-Lare "coding" (Join-Path $root "services\coding") @("manage.py", "serve") $codingEnv
Pop-Location
Push-Location $root
$pids += Start-Lare "app" $root @("-m", "monolith", "serve") @{}
Pop-Location
$pids | ConvertTo-Json | Set-Content (Join-Path $runDir "pids.json")
Write-Host "`nLARE running: http://127.0.0.1:8000/health   Logs: backend/.run/   Stop: ./stop-all.ps1"
