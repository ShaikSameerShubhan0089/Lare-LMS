# Health of the two local processes.
foreach ($s in @(@{n="app"; u="http://127.0.0.1:8000/health"}, @{n="coding"; u="http://127.0.0.1:8016/health"})) {
  try { $r = Invoke-RestMethod $s.u -TimeoutSec 3; Write-Host ("  {0,-7} ok" -f $s.n) -ForegroundColor Green }
  catch { Write-Host ("  {0,-7} DOWN" -f $s.n) -ForegroundColor Red }
}
