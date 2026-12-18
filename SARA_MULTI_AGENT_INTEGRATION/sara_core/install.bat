@echo off
title SARA Setup
cd /d "%~dp0"
echo ========================================
echo          S.A.R.A. - INSTALLER
echo ========================================
set VENV=.venv
if exist ".venv312\Scripts\python.exe" set VENV=.venv312
if exist ".venv\Scripts\python.exe" set VENV=.venv
if not exist "%VENV%\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    echo Python launcher not found. Install Python 3.12 64-bit and tick Add Python to PATH.
    pause
    exit /b 1
  )
  echo Creating Python 3.12 environment...
  py -3.12 -m venv .venv
  if errorlevel 1 (
    echo Could not create Python 3.12 environment.
    pause
    exit /b 1
  )
  set VENV=.venv
)
call "%VENV%\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Package installation had an error. Check the message above.
  echo If PyAudio fails, tell me the exact error text and I will adjust setup for your Python version.
  pause
  exit /b 1
)
if not exist .env copy .env.example .env
echo.
echo Setup complete. Run SARA using run.bat.
pause
