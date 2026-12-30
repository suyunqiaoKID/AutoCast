@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=python"
if exist "%USERPROFILE%\AppData\Local\Programs\Python\Python311\python.exe" set "PYTHON=%USERPROFILE%\AppData\Local\Programs\Python\Python311\python.exe"
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
if not exist "frontend\dist\index.html" (
  call npm.cmd --prefix frontend run build
  if errorlevel 1 exit /b 1
)
echo Studio http://127.0.0.1:8000/
echo HUD    http://127.0.0.1:8000/?hud
"%PYTHON%" -m backend %*
