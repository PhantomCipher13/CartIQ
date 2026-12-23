@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_exhibition.ps1" %*
exit /b %ERRORLEVEL%
