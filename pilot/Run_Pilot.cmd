@echo off
setlocal
pushd "%~dp0"
if not exist "..\.venv\Scripts\python.exe" (
    echo Follow the Python 3.12 setup steps in README.md first.
    popd
    if /i not "%~1"=="--no-pause" pause
    exit /b 1
)
"..\.venv\Scripts\python.exe" -u run_pilot.py
set "pilot_exit=%errorlevel%"
popd
if /i not "%~1"=="--no-pause" pause
exit /b %pilot_exit%
