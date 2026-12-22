@echo off
rem Windows: installs what's needed the first time, then starts the app.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if not exist .venv\Scripts\python.exe (
  echo Python 3 is needed. Install it from https://www.python.org/downloads/ and run this again.
  pause
  exit /b 1
)
echo Checking for required packages...
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  pause
  exit /b 1
)
.venv\Scripts\python.exe app.py
pause
