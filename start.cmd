@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Run setup.cmd first.
    pause
    exit /b 1
)
if not exist words.sqlite (
    echo Run setup.cmd first to build the dictionary.
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -X utf8 dalbit.pyw

