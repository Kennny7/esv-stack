param(
    [switch]$WithUI,
    [ValidateSet("local", "production")]
    [string]$Mode = "",
    [ValidateSet("", "off", "auto", "auto_in_prod")]
    [string]$MilvusMode = "",
    [string]$MilvusHost = "",
    [int]$MilvusPort = 0
)

$ErrorActionPreference = "Stop"
$StackRoot = Split-Path -Parent $PSScriptRoot
$WorkspaceRoot = Split-Path -Parent $StackRoot
$LogsDir = Join-Path $StackRoot "logs"
New-Item -ItemType Directory -Force -Path $LogsDir | Out-Null

# Load optional esv-stack/.env without overwriting explicit process environment variables
$StackEnvFile = Join-Path $StackRoot ".env"
if (Test-Path $StackEnvFile) {
    foreach ($line in Get-Content $StackEnvFile) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#") -or -not $trimmed.Contains("=")) { continue }
        $parts = $trimmed.Split("=", 2)
        $k = $parts[0].Trim()
        $v = $parts[1].Trim().Trim('"').Trim("'")
        if (-not [Environment]::GetEnvironmentVariable($k, "Process")) {
            [Environment]::SetEnvironmentVariable($k, $v, "Process")
        }
    }
}

function Resolve-SiblingDir {
    param([string]$EnvKey, [string]$Preferred, [string]$Lower)
    $fromEnv = [Environment]::GetEnvironmentVariable($EnvKey, "Process")
    if ($fromEnv) {
        $cand = Join-Path $WorkspaceRoot $fromEnv
        if (Test-Path $cand) { return $cand }
    }
    foreach ($name in @($Preferred, $Lower)) {
        $cand = Join-Path $WorkspaceRoot $name
        if (Test-Path $cand) { return $cand }
    }
    throw "Could not locate sibling repository '$Preferred' (or '$Lower') in $WorkspaceRoot. Run .\scripts\clone-stack.ps1 first."
}

$EvalGridDir = Resolve-SiblingDir -EnvKey "EVALGRID_DIR" -Preferred "EvalGrid" -Lower "evalgrid"
$SchemaPulseDir = Resolve-SiblingDir -EnvKey "SCHEMAPULSE_DIR" -Preferred "SchemaPulse" -Lower "schemapulse"
$VeriLoopDir = Resolve-SiblingDir -EnvKey "VERILOOP_DIR" -Preferred "VeriLoop" -Lower "veriloop"

$EffectiveMode = if ($Mode) { $Mode } elseif ($env:ESV_BACKEND_MODE) { $env:ESV_BACKEND_MODE } else { "local" }
$EffectiveMilvusMode = if ($MilvusMode) { $MilvusMode } elseif ($env:MILVUS_MODE) { $env:MILVUS_MODE } elseif ($EffectiveMode -eq "production") { "auto_in_prod" } else { "off" }
$EffectiveMilvusHost = if ($MilvusHost) { $MilvusHost } elseif ($env:MILVUS_HOST) { $env:MILVUS_HOST } else { "127.0.0.1" }
$EffectiveMilvusPort = if ($MilvusPort -gt 0) { $MilvusPort } elseif ($env:MILVUS_PORT) { [int]$env:MILVUS_PORT } else { 19530 }

# Check whether any demo port is already occupied
$demoPorts = @(18000, 28000, 38000)
if ($WithUI) { $demoPorts += @(14200, 24200, 34200) }
foreach ($p in $demoPorts) {
    $busy = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    if ($busy) {
        Write-Host "[WARN] Port $p is already in use. Run .\scripts\stop-demo.ps1 first if this is an older demo." -ForegroundColor Yellow
    }
}

# Probe Milvus TCP port only when MILVUS_MODE=auto
if ($EffectiveMilvusMode -eq "auto") {
    $probe = Test-NetConnection -ComputerName $EffectiveMilvusHost -Port $EffectiveMilvusPort -WarningAction SilentlyContinue
    if ($probe.TcpTestSucceeded) {
        Write-Host "[MILVUS] Reachable at ${EffectiveMilvusHost}:${EffectiveMilvusPort} (gRPC OK)" -ForegroundColor Green
    } else {
        Write-Host "[MILVUS] ${EffectiveMilvusHost}:${EffectiveMilvusPort} unreachable; falling back to local cosine vectors." -ForegroundColor Yellow
        $EffectiveMilvusMode = "off"
    }
}

# Forward optional LLM overrides from esv-stack/.env if provided
$SharedLLMEnv = @{}
foreach ($key in @("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY", "LLM_FALLBACK_BASE_URL", "LLM_FALLBACK_MODEL", "LLM_FALLBACK_ENDPOINTS", "LLM_REASONING_EFFORT", "LLM_TOKEN_MODE")) {
    $val = [Environment]::GetEnvironmentVariable($key, "Process")
    if ($val) { $SharedLLMEnv[$key] = $val }
}

$pids = @()

function Start-ServiceProcess {
    param(
        [string]$Name,
        [string]$WorkDir,
        [string]$FilePath,
        [string[]]$Arguments,
        [hashtable]$EnvVars,
        [string]$LogFile
    )
    $errLog = "$LogFile.err"
    $saved = @{}
    foreach ($k in $EnvVars.Keys) {
        $saved[$k] = [Environment]::GetEnvironmentVariable($k, "Process")
        [Environment]::SetEnvironmentVariable($k, $EnvVars[$k], "Process")
    }
    try {
        $proc = Start-Process -FilePath $FilePath -ArgumentList $Arguments -WorkingDirectory $WorkDir `
            -WindowStyle Hidden -RedirectStandardOutput $LogFile -RedirectStandardError $errLog -PassThru
        return @{ name = $Name; pid = $proc.Id; log = $LogFile }
    } finally {
        foreach ($k in $EnvVars.Keys) {
            [Environment]::SetEnvironmentVariable($k, $saved[$k], "Process")
        }
    }
}

Write-Host "`nStarting ESV Stack services (mode=$EffectiveMode, milvus=$EffectiveMilvusMode)..." -ForegroundColor Cyan

$spEnv = @{
    "SCHEMAPULSE_BACKEND_MODE" = $EffectiveMode
    "MILVUS_MODE" = $EffectiveMilvusMode
    "MILVUS_HOST" = $EffectiveMilvusHost
    "MILVUS_PORT" = "$EffectiveMilvusPort"
}
foreach ($k in $SharedLLMEnv.Keys) { $spEnv[$k] = $SharedLLMEnv[$k] }

$pids += Start-ServiceProcess -Name "SchemaPulse-API" `
    -WorkDir $SchemaPulseDir `
    -FilePath "uv" -Arguments @("run", "schemapulse", "serve", "--host", "127.0.0.1", "--port", "28000") `
    -EnvVars $spEnv `
    -LogFile (Join-Path $LogsDir "schemapulse-api.log")

$egEnv = @{
    "EVALGRID_BACKEND_MODE" = $EffectiveMode
    "MILVUS_MODE" = $EffectiveMilvusMode
    "MILVUS_HOST" = $EffectiveMilvusHost
    "MILVUS_PORT" = "$EffectiveMilvusPort"
}
foreach ($k in $SharedLLMEnv.Keys) { $egEnv[$k] = $SharedLLMEnv[$k] }

$pids += Start-ServiceProcess -Name "EvalGrid-API" `
    -WorkDir $EvalGridDir `
    -FilePath "uv" -Arguments @("run", "evalgrid", "serve", "--host", "127.0.0.1", "--port", "38000") `
    -EnvVars $egEnv `
    -LogFile (Join-Path $LogsDir "evalgrid-api.log")

$vlEnv = @{
    "VERILOOP_BACKEND_MODE" = $EffectiveMode
    "MILVUS_MODE" = $EffectiveMilvusMode
    "MILVUS_HOST" = $EffectiveMilvusHost
    "MILVUS_PORT" = "$EffectiveMilvusPort"
    "SCHEMAPULSE_ENABLED" = "true"
    "SCHEMAPULSE_BASE_URL" = "http://127.0.0.1:28000"
    "EVALGRID_EMIT_TELEMETRY" = "true"
    "EVALGRID_BASE_URL" = "http://127.0.0.1:38000"
}
foreach ($k in $SharedLLMEnv.Keys) { $vlEnv[$k] = $SharedLLMEnv[$k] }

$pids += Start-ServiceProcess -Name "VeriLoop-API" `
    -WorkDir $VeriLoopDir `
    -FilePath "uv" -Arguments @("run", "veriloop", "serve", "--host", "127.0.0.1", "--port", "18000") `
    -EnvVars $vlEnv `
    -LogFile (Join-Path $LogsDir "veriloop-api.log")

if ($WithUI) {
    Write-Host "Starting Angular dashboards on :14200 (VeriLoop), :24200 (SchemaPulse), :34200 (EvalGrid)..." -ForegroundColor Cyan
    $pids += Start-ServiceProcess -Name "VeriLoop-UI" `
        -WorkDir (Join-Path $VeriLoopDir "frontend") `
        -FilePath "npx.cmd" -Arguments @("ng", "serve", "--proxy-config", "proxy.conf.json", "--port", "14200") `
        -EnvVars @{} -LogFile (Join-Path $LogsDir "veriloop-ui.log")

    $pids += Start-ServiceProcess -Name "SchemaPulse-UI" `
        -WorkDir (Join-Path $SchemaPulseDir "frontend") `
        -FilePath "npx.cmd" -Arguments @("ng", "serve", "--proxy-config", "proxy.conf.json", "--port", "24200") `
        -EnvVars @{} -LogFile (Join-Path $LogsDir "schemapulse-ui.log")

    $pids += Start-ServiceProcess -Name "EvalGrid-UI" `
        -WorkDir (Join-Path $EvalGridDir "frontend") `
        -FilePath "npx.cmd" -Arguments @("ng", "serve", "--proxy-config", "proxy.conf.json", "--port", "34200") `
        -EnvVars @{} -LogFile (Join-Path $LogsDir "evalgrid-ui.log")
}

$pids | ConvertTo-Json | Set-Content -Path (Join-Path $LogsDir "demo_pids.json") -Encoding UTF8

function Wait-Endpoint {
    param([string]$Label, [string]$Url, [int]$TimeoutSec = 90)
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -TimeoutSec 2 -UseBasicParsing
            if ($resp.StatusCode -eq 200) {
                Write-Host "  [READY] $Label -> $Url" -ForegroundColor Green
                return
            }
        } catch {}
        Start-Sleep -Milliseconds 900
    }
    Write-Host "  [TIMEOUT] $Label did not respond at $Url (check logs in $LogsDir)" -ForegroundColor Red
}

Wait-Endpoint -Label "SchemaPulse (S)" -Url "http://127.0.0.1:28000/ready" -TimeoutSec 90
Wait-Endpoint -Label "EvalGrid (E)"    -Url "http://127.0.0.1:38000/ready" -TimeoutSec 90
Wait-Endpoint -Label "VeriLoop (V)"    -Url "http://127.0.0.1:18000/ready" -TimeoutSec 120

if ($WithUI) {
    Wait-Endpoint -Label "VeriLoop UI"    -Url "http://localhost:14200" -TimeoutSec 60
    Wait-Endpoint -Label "SchemaPulse UI" -Url "http://localhost:24200" -TimeoutSec 60
    Wait-Endpoint -Label "EvalGrid UI"    -Url "http://localhost:34200" -TimeoutSec 60
}

Write-Host "`n=================================================================" -ForegroundColor Cyan
Write-Host "  ESV STACK DEMO ENVIRONMENT IS LIVE" -ForegroundColor Green
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  EvalGrid (E)     API: http://127.0.0.1:38000/docs   $(if ($WithUI) {'| UI: http://localhost:34200'})"
Write-Host "  SchemaPulse (S)  API: http://127.0.0.1:28000/docs   $(if ($WithUI) {'| UI: http://localhost:24200'})"
Write-Host "  VeriLoop (V)     API: http://127.0.0.1:18000/docs   $(if ($WithUI) {'| UI: http://localhost:14200'})"
Write-Host ""
Write-Host "  Run demo (interactive):  ..\EvalGrid\.venv\Scripts\python.exe .\scripts\run_full_demo.py --step"
Write-Host "  Reset between demos:     .\scripts\reset-demo.ps1 -Mode soft"
Write-Host "  Stop all demo services:  .\scripts\stop-demo.ps1"
Write-Host "=================================================================" -ForegroundColor Cyan
