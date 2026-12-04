@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call SETUP_TECM.bat
if not exist ".venv\Scripts\python.exe" exit /b 1
.venv\Scripts\python.exe launch.py
pause
