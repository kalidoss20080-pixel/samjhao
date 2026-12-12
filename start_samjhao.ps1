# SAMJHAO One-Command Launcher (PowerShell)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$nodeDir = Join-Path $root "..\.tools\node-v22.14.0-win-x64"
if (Test-Path $nodeDir) {
    $env:PATH = "$nodeDir;" + $env:PATH
}

Write-Host "Starting SAMJHAO Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory (Join-Path $root "backend") `
    -PassThru

Write-Host "Starting SAMJHAO Frontend on http://localhost:5173 ..." -ForegroundColor Green
$npmCmd = if (Test-Path (Join-Path $nodeDir "npm.cmd")) { Join-Path $nodeDir "npm.cmd" } else { "npm.cmd" }
$frontendProc = Start-Process -FilePath $npmCmd `
    -ArgumentList "run", "dev" `
    -WorkingDirectory (Join-Path $root "frontend") `
    -PassThru

Write-Host "SAMJHAO is running!" -ForegroundColor Yellow
Write-Host "  Frontend: http://localhost:5173"
Write-Host "  API Docs: http://127.0.0.1:8000/docs"
Write-Host "Press Enter to stop both servers..."
Read-Host | Out-Null

Stop-Process -Id $backendProc.Id -ErrorAction SilentlyContinue
Stop-Process -Id $frontendProc.Id -ErrorAction SilentlyContinue
