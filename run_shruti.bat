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
if /i "%~1"=="--research" goto research
echo Open http://127.0.0.1:8766/ in your browser. No API key needed. Ctrl+C to stop.
".venv\Scripts\python.exe" -m shruti.cli workspace
exit /b %errorlevel%
:research
".venv\Scripts\python.exe" -m shruti.cli setup-local --configure
if errorlevel 1 goto fail
echo Open http://127.0.0.1:8766/ in your browser. Ctrl+C to stop.
".venv\Scripts\python.exe" -m shruti.cli console --allow-live
exit /b %errorlevel%
:fail
echo Setup stopped. Read the error above. No live requests have been sent.
pause
exit /b 1
