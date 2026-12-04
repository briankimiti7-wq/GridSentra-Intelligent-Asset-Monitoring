@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if errorlevel 1 goto done
.venv\Scripts\python.exe -m pytest -q
:done
pause
