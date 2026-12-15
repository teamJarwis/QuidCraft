@echo off
rem Starts the QuidCraft web app and opens it in the browser. Close this window to stop the server.
cd /d "%~dp0"
title QuidCraft - web app server
if "%PORT%"=="" set PORT=9090
echo Starting QuidCraft on http://127.0.0.1:%PORT% ...
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:%PORT%/"
python app\server.py
echo.
echo The server stopped. If it says the port is in use, another server window is already open.
pause
