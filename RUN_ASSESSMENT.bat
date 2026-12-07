@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First create .venv and install requirements.txt as explained in README.md.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -B -m unittest test_assessment -v
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -B reproduce.py
pause
