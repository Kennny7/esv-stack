param(
    [string]$Org = "Kennny7",
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"
$StackRoot = Split-Path -Parent $PSScriptRoot
$WorkspaceRoot = Split-Path -Parent $StackRoot

$repos = @(
    @{ Repo = "evalgrid"; Dir = "EvalGrid" },
    @{ Repo = "schemapulse"; Dir = "SchemaPulse" },
    @{ Repo = "veriloop"; Dir = "VeriLoop" }
)

Write-Host "Cloning ESV Stack sibling repositories into $WorkspaceRoot..." -ForegroundColor Cyan

foreach ($item in $repos) {
    $targetUpper = Join-Path $WorkspaceRoot $item.Dir
    $targetLower = Join-Path $WorkspaceRoot $item.Repo
    $target = if (Test-Path $targetUpper) { $targetUpper } elseif (Test-Path $targetLower) { $targetLower } else { $targetUpper }

    if (Test-Path $target) {
        Write-Host "  [SKIP] Already present: $target" -ForegroundColor Yellow
    } else {
        $url = "https://github.com/$Org/$($item.Repo).git"
        Write-Host "  [CLONE] $url -> $target" -ForegroundColor Green
        git clone $url $target
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to clone $url"
        }
    }

    $envExample = Join-Path $target ".env.example"
    $envFile = Join-Path $target ".env"
    if ((Test-Path $envExample) -and -not (Test-Path $envFile)) {
        Copy-Item $envExample $envFile
        Write-Host "  [ENV] Created $envFile from .env.example" -ForegroundColor Cyan
    }

    if (-not $SkipInstall) {
        Write-Host "  [SYNC] Running 'uv sync --dev' in $target..." -ForegroundColor Cyan
        Push-Location $target
        try {
            uv sync --dev
            if ($LASTEXITCODE -ne 0) {
                throw "uv sync failed in $target"
            }
        } finally {
            Pop-Location
        }
    }
}

Write-Host "`nESV Stack workspace is ready. Next step: .\scripts\start-demo.ps1" -ForegroundColor Green
