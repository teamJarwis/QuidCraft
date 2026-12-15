@echo off
rem "Try to break it" judge mode. Phones on the same Wi-Fi or phone hotspot join by scanning the QR code on the board;
rem the big screen shows every attempt, checked with the official referee's own rules. Close this window to stop.
cd /d "%~dp0"
title QuidCraft - judge mode
set HOST=0.0.0.0
if "%PORT%"=="" set PORT=9090
echo.
echo  1. Connect this laptop and the judges' phones to the same Wi-Fi or phone hotspot.
echo  2. If Windows asks whether Python may use the network, choose Allow (private networks).
echo  3. The judge board opens in a few seconds. Put it on the projector.
echo.
echo Phones see only the buyer's view: no costs, margins or owner pages. The owner password printed below
echo is needed only for the owner pages; this window is the only place it appears.
echo.
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:%PORT%/judge"
python app\server.py
echo.
echo The server stopped. If it says the port is in use, close the other server window first.
pause
