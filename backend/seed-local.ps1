<#
  seed-local.ps1 - fill a LOCAL SQLite app with three demo colleges
  (departments, HODs, faculty, students, management, events, posters).

  1. ./run-all.ps1 -DatabaseUrl "sqlite:///local"     (never the shared Postgres in .env)
  2. ./seed-local.ps1                                  (about 4 minutes)

  The seeder refuses to run if the app is not writing to backend/.data.
  Logins: backend/.run/local_logins.csv. Start over: ./stop-all.ps1, delete backend/.data.
#>
param([int]$PerSection = 5)

$root = $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "venv not found at $py" }

# Only the super admin login is taken from .env (the same one init-db created).
$envFile = Join-Path $root ".env"
if (Test-Path $envFile) {
  foreach ($l in (Get-Content $envFile)) {
    $t = $l.Trim()
    if ($t -match '^(SEED_ADMIN_EMAIL|SEED_ADMIN_PASSWORD)\s*=') {
      $i = $t.IndexOf("="); Set-Item "env:$($t.Substring(0, $i).Trim())" $t.Substring($i + 1).Trim()
    }
  }
}
& $py (Join-Path $root "seeds\seed_local_colleges.py") --per-section $PerSection
