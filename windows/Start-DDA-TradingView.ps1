param(
    [string]$TradingViewUrl = "https://www.tradingview.com/chart/",
    [int]$DebugPort = 9222
)

$ErrorActionPreference = "Stop"

# Check if CDP is already responding on loopback
try {
    $resp = Invoke-WebRequest -Uri "http://127.0.0.1:$DebugPort/json/version" -TimeoutSec 2 -UseBasicParsing
    if ($resp.StatusCode -eq 200) {
        Write-Host "Chrome CDP already active at http://127.0.0.1:$DebugPort" -ForegroundColor Green
        exit 0
    }
} catch {
    # Not running yet; continue to launch
}

$chromeCandidates = @(
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe"
)

$chromeExe = $chromeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $chromeExe) {
    Write-Error "Google Chrome executable not found in standard locations."
    exit 1
}

$profileDir = Join-Path $env:LOCALAPPDATA "DDA-Agent\ChromeProfile"
if (-not (Test-Path $profileDir)) {
    New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
}

Write-Host "Starting dedicated DDA Chrome profile with loopback CDP on 127.0.0.1:$DebugPort..." -ForegroundColor Cyan
Write-Host "Profile: $profileDir" -ForegroundColor DarkGray

$args = @(
    "--remote-debugging-port=$DebugPort",
    "--remote-debugging-address=127.0.0.1",
    "--user-data-dir=$profileDir",
    "--no-first-run",
    "--no-default-browser-check",
    $TradingViewUrl
)

Start-Process -FilePath $chromeExe -ArgumentList $args

$ready = $false
for ($i = 0; $i -lt 15; $i++) {
    Start-Sleep -Seconds 1
    try {
        $probe = Invoke-WebRequest -Uri "http://127.0.0.1:$DebugPort/json/version" -TimeoutSec 2 -UseBasicParsing
        if ($probe.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch {}
}

if ($ready) {
    Write-Host "Chrome DevTools Protocol ready at http://127.0.0.1:$DebugPort" -ForegroundColor Green
    exit 0
} else {
    Write-Warning "Chrome launched, but CDP did not respond within 15 seconds on 127.0.0.1:$DebugPort."
    exit 1
}
