@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found. Install Python 3.11 or 3.12 64-bit first.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv 2>nul
  if errorlevel 1 py -3.11 -m venv .venv
  if errorlevel 1 (
    echo Could not create bridge environment. Python 3.11 or 3.12 is required.
    pause
    exit /b 1
  )
)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r mcp_bridge\requirements.txt
if errorlevel 1 (
  echo Bridge dependency installation failed.
  pause
  exit /b 1
)
echo.
echo SARA MCP bridge dependencies installed.
echo Next: configure the MCP server in Munder Difflin using config\munder-difflin-mcp.example.json.
pause
