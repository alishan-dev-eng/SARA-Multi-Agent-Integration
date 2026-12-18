@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run setup_bridge.bat first.
 pause
 exit /b 1
)
set SARA_ROOT=%CD%\sara_core
.venv\Scripts\python.exe -c "from mcp_bridge.sara_mcp_server import get_sara_status; print(get_sara_status())"
pause
