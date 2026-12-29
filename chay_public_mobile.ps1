# Script bật Website Cầm Đồ Hoàng Long ra link HTTPS công khai cho điện thoại (4G / Wi-Fi)
Set-Location $PSScriptRoot

$cfPath = Join-Path $PSScriptRoot "tools\cloudflared.exe"
if (-not (Test-Path $cfPath)) {
    New-Item -ItemType Directory -Force -Path (Join-Path $PSScriptRoot "tools") | Out-Null
    Write-Host "==> Đang tải công cụ Cloudflare Tunnel chính thức..." -ForegroundColor Cyan
    Invoke-WebRequest -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $cfPath
}

Write-Host "==> [1/2] Khởi động Django Server trên 0.0.0.0:8000..." -ForegroundColor Green
$djangoProc = Start-Process -FilePath ".\.venv\Scripts\python.exe" -ArgumentList "manage.py runserver 0.0.0.0:8000" -PassThru -NoNewWindow

Start-Sleep -Seconds 2
Write-Host "==> [2/2] Đang mở đường dẫn HTTPS công khai cho điện thoại (nhấn Ctrl+C để tắt)..." -ForegroundColor Yellow
Write-Host "    (Tìm dòng có dạng https://xxxx-xxxx.trycloudflare.com bên dưới để mở trên điện thoại)" -ForegroundColor Cyan
try {
    & $cfPath tunnel --protocol http2 --no-autoupdate --url http://127.0.0.1:8000
} finally {
    if ($djangoProc -and -not $djangoProc.HasExited) {
        Stop-Process -Id $djangoProc.Id -Force -ErrorAction SilentlyContinue
    }
}
