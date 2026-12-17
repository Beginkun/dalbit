@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || goto :failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :failed
if not exist words.sqlite (
    ".venv\Scripts\python.exe" setup_dict.py || goto :failed
)
echo Setup complete. Double-click start.cmd.
pause
exit /b 0

:failed
echo Setup failed. Install Python 3.12 for Windows with the Python Launcher, then retry.
pause
exit /b 1

