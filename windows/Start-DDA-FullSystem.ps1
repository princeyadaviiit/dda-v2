param(
    [int]$CdpPort = 9222,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,
    [switch]$OpenDashboard
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

function Test-TcpPort {
    param([int]$Port)
    $conn = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (-not $conn) {
        $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    }
    return [bool]$conn
}

Write-Host "=== DDA Agent Full System Launcher (SIGNAL-ONLY MODE) ===" -ForegroundColor Cyan

# 1. Chrome CDP on 127.0.0.1:9222
if (-not (Test-TcpPort -Port $CdpPort)) {
    & (Join-Path $PSScriptRoot "Start-DDA-TradingView.ps1") -DebugPort $CdpPort
} else {
    Write-Host "[OK] Chrome CDP already listening on port $CdpPort" -ForegroundColor Green
}

# 2. FastAPI Backend + Orchestrator on 127.0.0.1:8000
if (-not (Test-TcpPort -Port $BackendPort)) {
    Write-Host "Starting FastAPI backend & orchestrator on 127.0.0.1:$BackendPort..." -ForegroundColor Cyan
    Start-Process -FilePath "python" `
        -ArgumentList @("-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "$BackendPort") `
        -WorkingDirectory $ProjectRoot `
        -WindowStyle Normal
} else {
    Write-Host "[OK] Backend already listening on port $BackendPort" -ForegroundColor Green
}

# 3. Next.js Dashboard on 127.0.0.1:3000
$DashboardDir = Join-Path $ProjectRoot "dashboard"
if (Test-Path (Join-Path $DashboardDir "package.json")) {
    if (-not (Test-TcpPort -Port $FrontendPort)) {
        $hasBuild = Test-Path (Join-Path $DashboardDir ".next\BUILD_ID")
        $npmCmd = if ($hasBuild) { "start" } else { "dev" }
        Write-Host "Starting Next.js dashboard ($npmCmd) on 127.0.0.1:$FrontendPort..." -ForegroundColor Cyan
        Start-Process -FilePath "cmd.exe" `
            -ArgumentList @("/c", "npm run $npmCmd -- -H 127.0.0.1 -p $FrontendPort") `
            -WorkingDirectory $DashboardDir `
            -WindowStyle Normal
    } else {
        Write-Host "[OK] Dashboard already listening on port $FrontendPort" -ForegroundColor Green
    }
} else {
    Write-Warning "Dashboard directory not yet initialized."
}

if ($OpenDashboard) {
    Start-Sleep -Seconds 3
    Start-Process "http://127.0.0.1:$FrontendPort"
}

Write-Host "Startup checks complete." -ForegroundColor Green
