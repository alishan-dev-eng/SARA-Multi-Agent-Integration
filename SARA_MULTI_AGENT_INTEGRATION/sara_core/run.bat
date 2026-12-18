@echo off
title SARA AI
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" app.py
  if errorlevel 1 pause
  exit /b
)
if exist ".venv312\Scripts\python.exe" (
  ".venv312\Scripts\python.exe" app.py
  if errorlevel 1 pause
  exit /b
)
echo Python environment not found. Please run install.bat first.
pause
