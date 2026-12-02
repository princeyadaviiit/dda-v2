param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,
    [switch]$IncludeChromeCdp,
    [int]$CdpPort = 9222
)

function Stop-ByPort {
    param([int]$Port, [string]$Label)
    $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (-not $conns) {
        Write-Host "[SKIP] Nothing listening on port $Port ($Label)" -ForegroundColor DarkGray
        return
    }
    $pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($p in $pids) {
        try {
            Stop-Process -Id $p -Force -ErrorAction Stop
            Write-Host "[STOPPED] $Label (PID $p on port $Port)" -ForegroundColor Yellow
        } catch {
            Write-Warning "Could not stop PID $p ($Label): $_"
        }
    }
}

Stop-ByPort -Port $BackendPort -Label "FastAPI Backend"
Stop-ByPort -Port $FrontendPort -Label "Next.js Dashboard"
if ($IncludeChromeCdp) {
    Stop-ByPort -Port $CdpPort -Label "Chrome CDP"
}
