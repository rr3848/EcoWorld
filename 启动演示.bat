@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   ECO WORLD 演示启动中，请稍候...
echo ============================================
python app.py
if errorlevel 1 (
  echo.
  echo 启动失败：请确认已安装 Python 并执行过
  echo     pip install -r requirements.txt
  echo.
  pause
)