# Script bật Website Cầm Đồ Hoàng Long ra link HTTPS công khai cho điện thoại (4G / Wi-Fi)
Set-Location $PSScriptRoot

$cfPath = Join-Path $PSScriptRoot "tools\cloudflared.exe"
if (-not (Test-Path $cfPath)) {
    New-Item -ItemType Directory -Force -Path (Join-Path $PSScriptRoot "tools") | Out-Null
    Write-Host "==> Đang tải công cụ Cloudflare Tunnel chính thức..." -ForegroundColor Cyan
    Invoke-WebRequest -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $cfPath
}

$pyExe = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $pyExe)) {
    Write-Host "LOI: Khong tim thay $pyExe" -ForegroundColor Red
    exit 1
}

# Tự động tắt tiến trình cũ bị kẹt trên cổng 8000 (nếu có) để tránh lỗi 502 Bad Gateway
$oldConns = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($oldConns) {
    foreach ($pid8000 in ($oldConns.OwningProcess | Select-Object -Unique)) {
        Stop-Process -Id $pid8000 -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 1
}

Write-Host "==> [1/2] Đang khởi động Django Server ngầm trên 127.0.0.1:8000..." -ForegroundColor Green
$djangoProc = Start-Process -FilePath $pyExe -ArgumentList "manage.py runserver 127.0.0.1:8000 --noreload" -WorkingDirectory $PSScriptRoot -PassThru -WindowStyle Hidden

Start-Sleep -Seconds 4
if ($djangoProc.HasExited) {
    Write-Host "LOI: Django Server bi tat dot ngot." -ForegroundColor Red
    exit 1
}

Write-Host "==> [2/2] Đang mở đường dẫn HTTPS công khai (chờ 3-5 giây sẽ hiện link https://...trycloudflare.com)..." -ForegroundColor Yellow
try {
    & $cfPath tunnel --protocol http2 --no-autoupdate --url http://127.0.0.1:8000
} finally {
    if ($djangoProc -and -not $djangoProc.HasExited) {
        Stop-Process -Id $djangoProc.Id -Force -ErrorAction SilentlyContinue
    }
}
