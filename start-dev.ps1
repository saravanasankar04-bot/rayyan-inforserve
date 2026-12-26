# Start Rayyan Inforserve (Backend + Frontend) in separate PowerShell windows
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting Django REST API on http://localhost:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\python.exe manage.py runserver 8000"

Write-Host "Starting Next.js Frontend on http://localhost:3000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"

Write-Host ""
Write-Host "Open http://localhost:3000 in your browser." -ForegroundColor Yellow
Write-Host "Swagger API Docs: http://localhost:8000/api/docs/" -ForegroundColor Yellow
