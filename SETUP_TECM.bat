@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python -m venv .venv
) else (
 py -3.15 -m venv .venv
)
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe manage.py init
if errorlevel 1 goto fail
echo Setup complete. Run START_TECM.bat.
exit /b 0
:fail
echo Setup failed. Keep this window open and read the error above.
pause
exit /b 1
