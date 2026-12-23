@echo off
cd /d "%~dp0"
if not exist frontend\dist\index.html (
 call npm.cmd ci --prefix frontend
 if errorlevel 1 goto failed
 call npm.cmd run build --prefix frontend
 if errorlevel 1 goto failed
)
uv sync --frozen
if errorlevel 1 goto failed
start "" powershell.exe -NoProfile -WindowStyle Hidden -Command "for ($i=0;$i -lt 40;$i++) {try {Invoke-RestMethod http://127.0.0.1:51483/healthz | Out-Null; Start-Process http://127.0.0.1:51483; break} catch {Start-Sleep -Milliseconds 500}}"
uv run --frozen garden serve
:failed
pause

