@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "runtime=python"
"%runtime%" -E -m tools.cluster codes
pause
