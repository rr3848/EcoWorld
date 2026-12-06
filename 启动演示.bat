@echo off
cd /d "%~dp0"
set "PY=python"
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
echo Starting ECO WORLD with: %PY%
"%PY%" app.py
if errorlevel 1 (
  echo.
  echo Failed to start. Install Python 3.10+ then run:
  echo     pip install -r requirements.txt
  echo.
  pause
)