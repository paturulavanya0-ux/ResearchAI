$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$nodeDir = "C:\Users\sudha\AppData\Local\Programs\nodejs"
if (Test-Path $nodeDir) {
    $env:Path = "$nodeDir;$env:Path"
}

Write-Host "Starting ResearchMate AI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$beJob = Start-Process -FilePath (Join-Path $root "backend\.venv\Scripts\python.exe") `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory (Join-Path $root "backend") `
    -PassThru

Write-Host "Starting ResearchMate AI Frontend on http://localhost:3000 ..." -ForegroundColor Cyan
$feJob = Start-Process -FilePath (Join-Path $nodeDir "node.exe") `
    -ArgumentList "node_modules\next\dist\bin\next", "start", "-p", "3000", "-H", "127.0.0.1" `
    -WorkingDirectory (Join-Path $root "frontend") `
    -PassThru

Write-Host "Both servers started!" -ForegroundColor Green
Write-Host "  Website : http://localhost:3000"
Write-Host "  API Docs: http://127.0.0.1:8000/docs"
Write-Host "Press Ctrl+C or close the server windows when finished."
Wait-Process -Id $beJob.Id, $feJob.Id
