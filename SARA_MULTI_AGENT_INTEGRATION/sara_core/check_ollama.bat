@echo off
title Check SARA Local AI
where ollama >nul 2>nul
if errorlevel 1 (
  echo Ollama is not available in PATH. Install/open Ollama for Windows first.
  echo https://ollama.com/download/windows
  pause
  exit /b 1
)
echo Checking local Ollama server...
curl -s http://localhost:11434/api/tags
echo.
echo If connection failed, open Ollama or run: ollama serve
echo If qwen2.5:1.5b is missing, run: ollama pull qwen2.5:1.5b
pause
