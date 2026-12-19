@echo off
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo .venv topilmadi. Avval run.bat orqali muhitni tayyorlang.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" bot\bot.py
pause
