@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "runtime=python"
"%runtime%" -E phase75/cluster.py codes
pause
