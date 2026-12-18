$ErrorActionPreference = "SilentlyContinue"
$StackRoot = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $StackRoot "logs\demo_pids.json"

if (Test-Path $PidFile) {
    $entries = Get-Content $PidFile | ConvertFrom-Json
    foreach ($entry in $entries) {
        $proc = Get-Process -Id $entry.pid -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host "Stopping $($entry.name) (PID $($entry.pid))..." -ForegroundColor Yellow
            Stop-Process -Id $entry.pid -Force -ErrorAction SilentlyContinue
        }
    }
    Remove-Item $PidFile -Force
}

$ports = @(18000, 28000, 38000, 14200, 24200, 34200)
foreach ($p in $ports) {
    $conns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        $owner = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
        if ($owner) {
            Write-Host "Freeing port $p (PID $($owner.Id) - $($owner.ProcessName))..." -ForegroundColor Yellow
            Stop-Process -Id $owner.Id -Force -ErrorAction SilentlyContinue
        }
    }
}

Write-Host "All ESV Stack demo processes stopped." -ForegroundColor Green
