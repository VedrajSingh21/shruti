@echo off
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 goto fail
set "LOCK_FLAG="
if /i "%~1"=="--research" goto research
if /i "%~1"=="--html" goto html
if /i "%~1"=="--lock" set "LOCK_FLAG=--lock"
where npm >nul 2>nul
if errorlevel 1 (
    echo Node.js/npm not found. Starting the Python project library instead.
    goto html
)
if not exist "web\node_modules\vite\bin\vite.js" (
    call npm --prefix web ci --ignore-scripts --no-audit --no-fund
    if errorlevel 1 goto fail
)
call npm --prefix web run build
if errorlevel 1 goto fail
echo Open http://127.0.0.1:8766/ in your browser. No API key needed. Ctrl+C to stop.
".venv\Scripts\python.exe" -m shruti.cli workspace --frontend web/dist %LOCK_FLAG%
exit /b %errorlevel%
:html
echo Open http://127.0.0.1:8766/ in your browser. Python workspace mode.
".venv\Scripts\python.exe" -m shruti.cli workspace %LOCK_FLAG%
exit /b %errorlevel%
:research
".venv\Scripts\python.exe" -m shruti.cli setup-local --configure
if errorlevel 1 goto fail
echo Open http://127.0.0.1:8767/ in your browser. Ctrl+C to stop.
".venv\Scripts\python.exe" -m shruti.cli console --port 8767 --allow-live
exit /b %errorlevel%
:fail
echo Setup stopped. Read the error above. No live requests have been sent.
pause
exit /b 1
