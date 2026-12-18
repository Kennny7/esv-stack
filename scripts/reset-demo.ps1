param(
    [ValidateSet("soft", "hard")]
    [string]$Mode = "soft",
    [switch]$ForceDownload,
    [switch]$Milvus,
    [string]$MilvusHost = "",
    [int]$MilvusPort = 0,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$StackRoot = Split-Path -Parent $PSScriptRoot
$WorkspaceRoot = Split-Path -Parent $StackRoot

$pyArgs = @((Join-Path $PSScriptRoot "reset_demo.py"), "--$Mode")
if ($ForceDownload) { $pyArgs += "--force-download" }
if ($Milvus) { $pyArgs += "--milvus" }
if ($MilvusHost) { $pyArgs += @("--milvus-host", $MilvusHost) }
if ($MilvusPort -gt 0) { $pyArgs += @("--milvus-port", "$MilvusPort") }
if ($DryRun) { $pyArgs += "--dry-run" }

$egPyUpper = Join-Path $WorkspaceRoot "EvalGrid\.venv\Scripts\python.exe"
$egPyLower = Join-Path $WorkspaceRoot "evalgrid\.venv\Scripts\python.exe"
$pythonExe = if (Test-Path $egPyUpper) { $egPyUpper } elseif (Test-Path $egPyLower) { $egPyLower } else { "python" }

& $pythonExe @pyArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
