param(
    [int]$CdpPort = 9222,
    [int]$BackendPort = 8001,
    [int]$FrontendPort = 3000,
    [switch]$NoBrowser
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

# 1. Chrome with TradingView + Loopback Chrome DevTools Protocol (127.0.0.1:9222)
if (-not (Test-TcpPort -Port $CdpPort)) {
    & (Join-Path $PSScriptRoot "Start-DDA-TradingView.ps1") -DebugPort $CdpPort
} else {
    Write-Host "[OK] Chrome DevTools CDP & TradingView session already listening on 127.0.0.1:$CdpPort" -ForegroundColor Green
}

# 2. Verify Antigravity CLI Thinking Engine & MCP registrations (tradingview + chrome-devtools)
$agyCmd = Get-Command agy -ErrorAction SilentlyContinue
if (-not $agyCmd -and (Test-Path "$env:LOCALAPPDATA\agy\bin\agy.exe")) {
    $agyExe = "$env:LOCALAPPDATA\agy\bin\agy.exe"
} elseif ($agyCmd) {
    $agyExe = $agyCmd.Source
} else {
    $agyExe = $null
}

if ($agyExe) {
    $agyVer = (& $agyExe --version 2>$null | Select-Object -First 1)
    Write-Host "[OK] Antigravity CLI Thinking Engine: $agyVer ($agyExe)" -ForegroundColor Green
    $mcpList = (& $agyExe mcp list 2>$null | Out-String)
    if ($mcpList -notmatch "tradingview") {
        Write-Host "[WARN] Registering tradingview MCP with Antigravity CLI..." -ForegroundColor Yellow
        & $agyExe mcp add tradingview node "D:\claude\tradingview-mcp\src\server.js" | Out-Null
    }
    if ($mcpList -notmatch "chrome-devtools") {
        $cdmPath = "$env:LOCALAPPDATA\npm-cache\_npx\15c61037b1978c83\node_modules\chrome-devtools-mcp\build\src\bin\chrome-devtools-mcp.js"
        if (Test-Path $cdmPath) {
            Write-Host "[WARN] Registering chrome-devtools MCP with Antigravity CLI..." -ForegroundColor Yellow
            & $agyExe mcp add chrome-devtools node $cdmPath "--browserUrl" "http://127.0.0.1:$CdpPort" "--no-usage-statistics" | Out-Null
        }
    }
} else {
    Write-Warning "Antigravity CLI (agy.exe) not found in PATH or %LOCALAPPDATA%\agy\bin."
}

# 3. FastAPI Backend + Continuous 15m Orchestrator on 127.0.0.1:8001
if (-not (Test-TcpPort -Port $BackendPort)) {
    Write-Host "Starting FastAPI backend & continuous orchestrator on 127.0.0.1:$BackendPort..." -ForegroundColor Cyan
    Start-Process -FilePath "python" `
        -ArgumentList @("-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "$BackendPort") `
        -WorkingDirectory $ProjectRoot `
        -WindowStyle Normal
} else {
    Write-Host "[OK] Backend already listening on port $BackendPort" -ForegroundColor Green
}

# 4. Next.js Production Dashboard on 127.0.0.1:3000
$DashboardDir = Join-Path $ProjectRoot "dashboard"
if (Test-Path (Join-Path $DashboardDir "package.json")) {
    if (-not (Test-Path (Join-Path $DashboardDir ".next\BUILD_ID"))) {
        Write-Host "Building Next.js production dashboard bundle..." -ForegroundColor Cyan
        npm --prefix $DashboardDir run build
    }
    if (-not (Test-TcpPort -Port $FrontendPort)) {
        Write-Host "Starting Next.js dashboard on 127.0.0.1:$FrontendPort..." -ForegroundColor Cyan
        Start-Process -FilePath "cmd.exe" `
            -ArgumentList @("/c", "npm run start -- -H 127.0.0.1 -p $FrontendPort") `
            -WorkingDirectory $DashboardDir `
            -WindowStyle Normal
    } else {
        Write-Host "[OK] Dashboard already listening on port $FrontendPort" -ForegroundColor Green
    }
} else {
    Write-Warning "Dashboard directory not initialized."
}

if (-not $NoBrowser) {
    Start-Sleep -Seconds 3
    Start-Process "http://127.0.0.1:$FrontendPort"
}

Write-Host ""
Write-Host "All DDA Agent services started:" -ForegroundColor Green
Write-Host "  - TradingView & Chrome DevTools CDP : http://127.0.0.1:$CdpPort/json/list"
Write-Host "  - FastAPI Backend & Orchestrator    : http://127.0.0.1:$BackendPort/api/health"
Write-Host "  - Plain-White Terminal Dashboard    : http://127.0.0.1:$FrontendPort"
